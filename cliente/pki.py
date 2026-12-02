"""PKI no cliente (T-012): CSR, cadeia, LCR e revogação.

A cadeia é verificada explicitamente (ADR-007): `verify_directly_issued_by` só confere
nome do emissor e assinatura, então validade, basicConstraints/pathlen, EKU, CN = id e a
ancoragem na raiz de confiança são checados aqui. Só `cryptography` e a biblioteca padrão.
"""
import re

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from cripto import exportar_p256_cifrada  # noqa: F401  (contrato do TDD §4.7)

ORGANIZACAO = "Rede Cerrado Saude"
PAIS = "BR"
_ID_RE = re.compile(r"[a-z][a-z0-9_-]{1,31}")  # ADR-009
_PEM_CRL = re.compile(
    rb"-----BEGIN X509 CRL-----.*?-----END X509 CRL-----", re.DOTALL
)


class ErroPki(Exception):
    """Falha de validação com `causa` (código curto) e mensagem explicativa."""

    def __init__(self, causa: str, detalhe: str):
        super().__init__(f"{causa}: {detalhe}")
        self.causa = causa
        self.detalhe = detalhe


def _carregar_cert(pem, papel: str) -> x509.Certificate:
    try:
        return x509.load_pem_x509_certificate(pem if isinstance(pem, bytes) else pem.encode("utf-8"))
    except Exception:
        raise ErroPki("certificado_ilegivel", f"não foi possível ler o certificado ({papel})") from None


def criar_csr(chave_p256, id_usuario: str) -> bytes:
    """CSR PEM só com o DN `C=BR, O=Rede Cerrado Saude, CN=<id>`; sem SAN nem extensões.

    O e-mail no SAN é acrescentado pela AC (`emitir.sh` recusa CSR com extensões).
    """
    if not isinstance(chave_p256, ec.EllipticCurvePrivateKey) or not isinstance(
        chave_p256.curve, ec.SECP256R1
    ):
        raise ValueError("a chave do CSR deve ser P-256")
    if not _ID_RE.fullmatch(id_usuario):
        raise ValueError("id de usuário inválido")
    nome = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, PAIS),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, ORGANIZACAO),
            x509.NameAttribute(NameOID.COMMON_NAME, id_usuario),
        ]
    )
    csr = x509.CertificateSigningRequestBuilder().subject_name(nome).sign(chave_p256, hashes.SHA256())
    return csr.public_bytes(Encoding.PEM)


def _validade(cert: x509.Certificate, agora, papel: str):
    if agora < cert.not_valid_before_utc:
        raise ErroPki("ainda_nao_valido", f"certificado ({papel}) ainda não é válido")
    if agora > cert.not_valid_after_utc:
        raise ErroPki("expirado", f"certificado ({papel}) expirado")


def _basic(cert: x509.Certificate, papel: str):
    try:
        return cert.extensions.get_extension_for_class(x509.BasicConstraints).value
    except x509.ExtensionNotFound:
        return None


def _emitido_por(cert, emissor, papel: str):
    try:
        cert.verify_directly_issued_by(emissor)
    except Exception:
        raise ErroPki("emissor_invalido", f"o certificado ({papel}) não foi emitido pelo emissor esperado") from None


def _cn(cert: x509.Certificate):
    cns = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    return cns[0].value if len(cns) == 1 else None


def validar_cadeia(cert_pem, raiz_pem, inter_pem, agora, id_esperado: str) -> x509.Certificate:
    """folha → intermediária → raiz. Devolve a folha ou levanta ErroPki com a causa.

    `agora` é um datetime com fuso UTC. A raiz é a âncora de confiança (autoassinada, CA:TRUE).
    """
    raiz = _carregar_cert(raiz_pem, "raiz")
    inter = _carregar_cert(inter_pem, "intermediária")
    folha = _carregar_cert(cert_pem, "folha")

    # raiz: âncora autoassinada, CA, válida
    _emitido_por(raiz, raiz, "raiz")
    bc = _basic(raiz, "raiz")
    if bc is None or not bc.ca:
        raise ErroPki("raiz_nao_e_ca", "a raiz de confiança não é CA")
    _validade(raiz, agora, "raiz")

    # intermediária: emitida pela raiz, CA com pathlen 0, válida
    _emitido_por(inter, raiz, "intermediária")
    bc = _basic(inter, "intermediária")
    if bc is None or not bc.ca:
        raise ErroPki("intermediaria_nao_e_ca", "a intermediária não é CA")
    if bc.path_length != 0:
        raise ErroPki("pathlen_invalido", "a intermediária deve ter pathlen:0")
    _validade(inter, agora, "intermediária")

    # folha: emitida pela intermediária, não-CA, clientAuth, CN = id, válida
    _emitido_por(folha, inter, "folha")
    bc = _basic(folha, "folha")
    if bc is not None and bc.ca:
        raise ErroPki("folha_e_ca", "o certificado do usuário não pode ser CA")
    try:
        eku = folha.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
    except x509.ExtensionNotFound:
        raise ErroPki("eku_ausente", "o certificado não tem extendedKeyUsage clientAuth") from None
    if ExtendedKeyUsageOID.CLIENT_AUTH not in eku:
        raise ErroPki("eku_invalido", "o certificado não permite clientAuth")
    if _cn(folha) != id_esperado:
        raise ErroPki("cn_diferente_do_id", "o CN do certificado não é o id esperado")
    _validade(folha, agora, "folha")
    return folha


def validar_lcr(lcr_pem, raiz_pem, inter_pem, agora) -> list:
    """Separa as LCRs do arquivo (raiz + intermediária), confere assinatura e prazo.

    Falha fechada (ADR-006): LCR vencida, ilegível, de emissor desconhecido ou ausente é erro.
    """
    raiz = _carregar_cert(raiz_pem, "raiz")
    inter = _carregar_cert(inter_pem, "intermediária")
    dados = lcr_pem if isinstance(lcr_pem, bytes) else lcr_pem.encode("utf-8")
    blocos = _PEM_CRL.findall(dados)
    if not blocos:
        raise ErroPki("lcr_ilegivel", "nenhuma LCR encontrada")
    lcrs, vistos = [], set()
    for bloco in blocos:
        try:
            crl = x509.load_pem_x509_crl(bloco)
        except Exception:
            raise ErroPki("lcr_ilegivel", "não foi possível ler uma das LCRs") from None
        if crl.issuer == inter.subject and inter.subject != raiz.subject:
            emissor, nome = inter, "intermediária"
        elif crl.issuer == raiz.subject:
            emissor, nome = raiz, "raiz"
        else:
            raise ErroPki("lcr_emissor_desconhecido", "LCR de emissor que não é a raiz nem a intermediária")
        if not crl.is_signature_valid(emissor.public_key()):
            raise ErroPki("lcr_assinatura_invalida", f"assinatura inválida na LCR da {nome}")
        if crl.next_update_utc is None or agora > crl.next_update_utc:
            raise ErroPki("lcr_vencida", f"LCR da {nome} vencida")
        if agora < crl.last_update_utc:
            raise ErroPki("lcr_futura", f"LCR da {nome} ainda não vale")
        vistos.add(nome)
        lcrs.append(crl)
    if vistos != {"raiz", "intermediária"}:
        raise ErroPki("lcr_incompleta", "faltou a LCR da raiz ou da intermediária")
    return lcrs


def revogado(cert: x509.Certificate, lcrs) -> bool:
    """Verdadeiro se o número de série consta na LCR do mesmo emissor do certificado."""
    for crl in lcrs:
        if crl.issuer != cert.issuer:
            continue
        if crl.get_revoked_certificate_by_serial_number(cert.serial_number) is not None:
            return True
    return False
