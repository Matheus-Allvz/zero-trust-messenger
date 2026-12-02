"""Criptografia do cliente do Mensageiro Seguro (T-011).

Só `cryptography` e a biblioteca padrão. Esta etapa traz: canonização (única fonte de
AAD e de bytes assinados), Base64 estrito, geração das chaves, arquivo de chaves
(`chaves.enc`, TDD §5.1) e estado local (`estado.enc`, TDD §5.5).
"""
import base64
import binascii
import datetime as dt
import hashlib
import json
import os
import re

from cryptography import x509
from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

VERSAO_ARQUIVO = 1
TAM_SAL = 16
TAM_NONCE = 12
SCRYPT_N = 2 ** 15
SCRYPT_R = 8
SCRYPT_P = 1
TAM_CHAVE = 32
MSG_ABERTURA = "Não foi possível abrir as chaves."


class ErroAbertura(Exception):
    """Falha única ao abrir arquivo de chaves ou estado (AC-007.8).

    A mensagem é sempre a mesma: não revela se o arquivo existe nem qual parte falhou.
    """

    def __init__(self):
        super().__init__(MSG_ABERTURA)


# --- canonização e Base64 -------------------------------------------------------------

def _validar_tipos(obj):
    if isinstance(obj, bool):
        raise TypeError("booleano não é permitido no JSON canônico")
    if isinstance(obj, (str, int)):
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                raise TypeError("chave do objeto deve ser texto")
            _validar_tipos(v)
        return
    if isinstance(obj, (list, tuple)):
        for v in obj:
            _validar_tipos(v)
        return
    raise TypeError(f"tipo não permitido no JSON canônico: {type(obj).__name__}")


def canonizar(obj) -> bytes:
    """JSON canônico: chaves ordenadas, separadores ',' e ':', ASCII com escapes, UTF-8.

    Só strings e inteiros (além de objetos e listas que os contenham).
    """
    _validar_tipos(obj)
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def b64e(dados: bytes) -> str:
    return base64.b64encode(dados).decode("ascii")


def b64d(texto: str) -> bytes:
    """Base64 padrão estrito: decodifica e recodifica para comparar."""
    if not isinstance(texto, str):
        raise ValueError("Base64 inválido")
    try:
        dados = base64.b64decode(texto.encode("ascii"), validate=True)
    except (binascii.Error, UnicodeEncodeError, ValueError):
        raise ValueError("Base64 inválido") from None
    if b64e(dados) != texto:
        raise ValueError("Base64 não canônico")
    return dados


def carregar_json(dados: bytes):
    """Lê JSON rejeitando chaves repetidas (o receptor depois valida e re-serializa)."""

    def sem_repetidas(pares):
        obj = {}
        for k, v in pares:
            if k in obj:
                raise ValueError("chave repetida")
            obj[k] = v
        return obj

    return json.loads(dados.decode("utf-8"), object_pairs_hook=sem_repetidas)


# --- chaves ---------------------------------------------------------------------------

def gerar_chaves() -> dict:
    """Gera P-256 (TLS e assinatura do pacote), Ed25519 (mensagens) e X25519 (acordo)."""
    return {
        "p256": ec.generate_private_key(ec.SECP256R1()),
        "ed25519": ed25519.Ed25519PrivateKey.generate(),
        "x25519": x25519.X25519PrivateKey.generate(),
    }


def _der(chave) -> bytes:
    return chave.private_bytes(
        serialization.Encoding.DER,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )


def _carregar(der: bytes, tipo):
    chave = serialization.load_der_private_key(der, password=None)
    if not isinstance(chave, tipo):
        raise ValueError("tipo de chave inesperado")
    if tipo is ec.EllipticCurvePrivateKey and not isinstance(chave.curve, ec.SECP256R1):
        raise ValueError("curva inesperada")
    return chave


def exportar_p256_cifrada(chave, senha: str) -> bytes:
    """PKCS#8 PEM cifrado com a senha do usuário; só para a tmpfs do mTLS (ADR-007)."""
    return chave.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(senha.encode("utf-8")),
    )


_TIPOS = {
    "p256": ec.EllipticCurvePrivateKey,
    "ed25519": ed25519.Ed25519PrivateKey,
    "x25519": x25519.X25519PrivateKey,
}


# --- contêiner binário (§5.1 e §5.5) --------------------------------------------------

def _derivar(senha: str, sal: bytes) -> bytes:
    kdf = Scrypt(salt=sal, length=TAM_CHAVE, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
    return kdf.derive(senha.encode("utf-8"))


def _cifrar_container(senha: str, aad: bytes, claro: bytes) -> bytes:
    sal = os.urandom(TAM_SAL)
    nonce = os.urandom(TAM_NONCE)
    cifrado = AESGCM(_derivar(senha, sal)).encrypt(nonce, claro, aad)
    return bytes([VERSAO_ARQUIVO]) + sal + nonce + cifrado


def _abrir_container(senha: str, aad: bytes, blob) -> bytes:
    """Qualquer falha vira ErroAbertura (mesma mensagem)."""
    try:
        if not isinstance(blob, (bytes, bytearray)):
            raise ErroAbertura()
        blob = bytes(blob)
        minimo = 1 + TAM_SAL + TAM_NONCE + 16
        if len(blob) < minimo or blob[0] != VERSAO_ARQUIVO:
            raise ErroAbertura()
        sal = blob[1:1 + TAM_SAL]
        nonce = blob[1 + TAM_SAL:1 + TAM_SAL + TAM_NONCE]
        cifrado = blob[1 + TAM_SAL + TAM_NONCE:]
        return AESGCM(_derivar(senha, sal)).decrypt(nonce, cifrado, aad)
    except ErroAbertura:
        raise
    except (InvalidTag, ValueError, TypeError, UnicodeError):
        raise ErroAbertura() from None


# --- arquivo de chaves ----------------------------------------------------------------

def _aad_chaves(id_usuario: str) -> bytes:
    return id_usuario.encode("utf-8")


def cifrar_arquivo_chaves(id_usuario: str, senha: str, chaves: dict) -> bytes:
    claro = canonizar({nome: b64e(_der(chaves[nome])) for nome in _TIPOS})
    return _cifrar_container(senha, _aad_chaves(id_usuario), claro)


def abrir_arquivo_chaves(id_usuario: str, senha: str, blob) -> dict:
    try:
        claro = _abrir_container(senha, _aad_chaves(id_usuario), blob)
        obj = carregar_json(claro)
        if not isinstance(obj, dict) or set(obj) != set(_TIPOS):
            raise ErroAbertura()
        return {nome: _carregar(b64d(obj[nome]), tipo) for nome, tipo in _TIPOS.items()}
    except ErroAbertura:
        raise
    except Exception:
        raise ErroAbertura() from None


# --- estado local ---------------------------------------------------------------------

def _aad_estado(id_usuario: str) -> bytes:
    return f"mensageiro-v1|estado|{id_usuario}".encode("utf-8")


def cifrar_estado(id_usuario: str, senha: str, estado: dict) -> bytes:
    return _cifrar_container(senha, _aad_estado(id_usuario), canonizar(estado))


def abrir_estado(id_usuario: str, senha: str, blob) -> dict:
    try:
        obj = carregar_json(_abrir_container(senha, _aad_estado(id_usuario), blob))
        if not isinstance(obj, dict):
            raise ErroAbertura()
        return obj
    except ErroAbertura:
        raise
    except Exception:
        raise ErroAbertura() from None


# --- pacote público (TDD §5.2) --------------------------------------------------------

_ID_RE = re.compile(r"[a-z][a-z0-9_-]{1,31}")  # ADR-009
_DATA_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
_CAMPOS_PACOTE = {"corpo", "assinatura_ed25519", "assinatura_p256"}
_CAMPOS_CORPO = {"tipo", "versao", "id", "ed25519_pub", "x25519_pub", "certificado_pem", "publicado_em"}


def _pub_bruta(chave) -> bytes:
    return chave.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def montar_pacote(id_usuario: str, chaves: dict, cert_pem, agora: dt.datetime) -> dict:
    """Monta o pacote e o assina duas vezes sobre `canonizar(corpo)`.

    Ed25519 com a chave do próprio corpo; ECDSA-SHA256 com a chave do certificado. A segunda
    assinatura prende a Ed25519 e a X25519 ao certificado (AC-008.3).
    """
    cert_pem = cert_pem.decode("utf-8") if isinstance(cert_pem, bytes) else cert_pem
    cert = x509.load_pem_x509_certificate(cert_pem.encode("utf-8"))
    if cert.public_key().public_numbers() != chaves["p256"].public_key().public_numbers():
        raise ValueError("o certificado não é da chave P-256 deste usuário")
    corpo = {
        "tipo": "pacote-publico",
        "versao": 1,
        "id": id_usuario,
        "ed25519_pub": b64e(_pub_bruta(chaves["ed25519"])),
        "x25519_pub": b64e(_pub_bruta(chaves["x25519"])),
        "certificado_pem": cert_pem,
        "publicado_em": agora.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if not _ID_RE.fullmatch(id_usuario):
        raise ValueError("id de usuário inválido")
    dados = canonizar(corpo)
    return {
        "corpo": corpo,
        "assinatura_ed25519": b64e(chaves["ed25519"].sign(dados)),
        "assinatura_p256": b64e(chaves["p256"].sign(dados, ec.ECDSA(hashes.SHA256()))),
    }


def _erro_pacote(causa: str, detalhe: str):
    import pki  # import tardio: pki importa este módulo

    return pki.ErroPki(causa, detalhe)


def validar_forma_pacote(pacote) -> dict:
    """Passo 0: só a estrutura e os tipos (campos exatos, tamanhos). Devolve o corpo."""
    try:
        if not isinstance(pacote, dict) or set(pacote) != _CAMPOS_PACOTE:
            raise ValueError("campos do pacote")
        c = pacote["corpo"]
        if not isinstance(c, dict) or set(c) != _CAMPOS_CORPO:
            raise ValueError("campos do corpo")
        if c["tipo"] != "pacote-publico":
            raise ValueError("tipo")
        if not isinstance(c["versao"], int) or isinstance(c["versao"], bool) or c["versao"] != 1:
            raise ValueError("versão")
        if not isinstance(c["id"], str) or not _ID_RE.fullmatch(c["id"]):
            raise ValueError("id")
        for k in ("ed25519_pub", "x25519_pub"):
            if len(b64d(c[k])) != 32:
                raise ValueError(k)
        pem = c["certificado_pem"]
        if not isinstance(pem, str) or not pem.startswith("-----BEGIN CERTIFICATE-----"):
            raise ValueError("certificado")
        if not isinstance(c["publicado_em"], str) or not _DATA_RE.fullmatch(c["publicado_em"]):
            raise ValueError("publicado_em")
        dt.datetime.strptime(c["publicado_em"], "%Y-%m-%dT%H:%M:%SZ")
        if len(b64d(pacote["assinatura_ed25519"])) != 64:
            raise ValueError("assinatura_ed25519")
        if not b64d(pacote["assinatura_p256"]):
            raise ValueError("assinatura_p256")
    except (ValueError, TypeError, KeyError):
        raise _erro_pacote("pacote_malformado", "pacote com estrutura inválida") from None
    return c


def impressao(pacote: dict) -> str:
    """SHA-256 hex de `ed25519_pub ‖ x25519_pub` (brutos), usado na fixação (TOFU)."""
    c = pacote["corpo"]
    return hashlib.sha256(b64d(c["ed25519_pub"]) + b64d(c["x25519_pub"])).hexdigest()


def verificar_assinaturas_pacote(pacote: dict, cert: x509.Certificate) -> None:
    """Passo 3: Ed25519 (chave do corpo) e ECDSA-SHA256 (chave do certificado) sobre `canonizar(corpo)`."""
    c = pacote["corpo"]
    dados = canonizar(c)
    try:
        ed25519.Ed25519PublicKey.from_public_bytes(b64d(c["ed25519_pub"])).verify(
            b64d(pacote["assinatura_ed25519"]), dados)
    except (InvalidSignature, ValueError):
        raise _erro_pacote("assinatura_ed25519_invalida", "assinatura Ed25519 do pacote inválida") from None
    chave = cert.public_key()
    if not isinstance(chave, ec.EllipticCurvePublicKey) or not isinstance(chave.curve, ec.SECP256R1):
        raise _erro_pacote("vinculo_invalido", "o certificado não tem chave P-256")
    try:
        chave.verify(b64d(pacote["assinatura_p256"]), dados, ec.ECDSA(hashes.SHA256()))
    except (InvalidSignature, ValueError):
        raise _erro_pacote("assinatura_p256_invalida", "assinatura P-256 do pacote inválida") from None


def validar_pacote(pacote, id_esperado: str, raiz_pem, inter_pem, lcrs, agora) -> dict:
    """Valida o pacote por inteiro e devolve o corpo; qualquer falha é `pki.ErroPki`.

    Ordem: forma; `corpo.id` = id esperado; cadeia, validade, EKU e CN = id; revogação
    (`lcrs` já validadas por `pki.validar_lcr`); assinaturas e vínculo. A fixação (TOFU) é
    decidida por quem chama, antes da cadeia (§7.1).
    """
    import pki

    corpo = validar_forma_pacote(pacote)
    if corpo["id"] != id_esperado:
        raise _erro_pacote("id_diferente", "corpo.id difere do usuário esperado")
    folha = pki.validar_cadeia(corpo["certificado_pem"], raiz_pem, inter_pem, agora, corpo["id"])
    if pki.revogado(folha, lcrs):
        raise _erro_pacote("revogado", "certificado do pacote revogado")
    verificar_assinaturas_pacote(pacote, folha)
    return corpo


# --- envelope (TDD §5.3 e §7.1, passos 3-9) -------------------------------------------

MAX_TEXTO = 8 * 1024  # bytes em UTF-8


class ErroEnvelope(ValueError):
    """Entrada inválida para montar o envelope (nada é cifrado nem enviado)."""


def info_hkdf(de: str, para: str) -> bytes:
    return f"mensageiro-v1|{de}|{para}".encode("utf-8")


def derivar_chave_mensagem(segredo: bytes, sal: bytes, de: str, para: str) -> bytearray:
    """HKDF-SHA256, sal do cabeçalho, info `mensageiro-v1|<de>|<para>`, 32 B, em bytearray (zerável)."""
    return bytearray(HKDF(algorithm=hashes.SHA256(), length=32, salt=sal, info=info_hkdf(de, para)).derive(segredo))


def montar_envelope(de: str, para: str, texto: str, chaves_de: dict, pacote_para: dict,
                    agora: dt.datetime) -> dict:
    """Cifra e assina uma mensagem de `de` para `para` (o pacote do destinatário já foi validado).

    Efêmera X25519 nova por envelope, descartada ao sair; HKDF-SHA256; AES-256-GCM com o cabeçalho
    canônico como AAD; Ed25519 sobre `cab ‖ nonce ‖ cifrado`.
    """
    for nome in (de, para):
        if not isinstance(nome, str) or not _ID_RE.fullmatch(nome):
            raise ErroEnvelope("identificador inválido")
    if not isinstance(texto, str):
        raise ErroEnvelope("o texto deve ser texto")
    try:
        claro = texto.encode("utf-8")
    except UnicodeEncodeError:
        raise ErroEnvelope("o texto não é UTF-8 válido") from None
    if len(claro) > MAX_TEXTO:
        raise ErroEnvelope("texto acima de 8 KiB")
    pub_dest = x25519.X25519PublicKey.from_public_bytes(b64d(pacote_para["corpo"]["x25519_pub"]))

    efemera = x25519.X25519PrivateKey.generate()          # nova a cada envio
    sal = os.urandom(16)
    chave = derivar_chave_mensagem(efemera.exchange(pub_dest), sal, de, para)
    try:
        cabecalho = {
            "versao": 1,
            "de": de,
            "para": para,
            "id": os.urandom(16).hex(),
            "momento": int(agora.timestamp()),
            "efemera_pub": b64e(_pub_bruta(efemera)),
            "sal": b64e(sal),
        }
        cab = canonizar(cabecalho)
        nonce = os.urandom(12)
        cifrado = AESGCM(bytes(chave)).encrypt(nonce, claro, cab)
        assinatura = chaves_de["ed25519"].sign(cab + nonce + cifrado)
    finally:
        for i in range(len(chave)):                         # melhor esforço (README: limite do Python)
            chave[i] = 0
        del efemera                                         # a privada da efêmera não sai desta função
    return {"cabecalho": cabecalho, "nonce": b64e(nonce), "cifrado": b64e(cifrado), "assinatura": b64e(assinatura)}


# --- recebimento (TDD §7.2) -----------------------------------------------------------

JANELA_PASSADO = dt.timedelta(days=7)
JANELA_FUTURO = dt.timedelta(minutes=5)
_HEX32 = re.compile(r"[0-9a-f]{32}")
_CAMPOS_ENVELOPE = {"cabecalho", "nonce", "cifrado", "assinatura"}
_CAMPOS_CABECALHO = {"versao", "de", "para", "id", "momento", "efemera_pub", "sal"}

# subcausa mostrada ao usuário para cada causa de `pki.ErroPki` (verificação 2)
_SUBCAUSA = {
    "pacote_ausente": "busca",
    "lcr_ilegivel": "lcr", "lcr_vencida": "lcr", "lcr_futura": "lcr", "lcr_assinatura_invalida": "lcr",
    "lcr_emissor_desconhecido": "lcr", "lcr_incompleta": "lcr", "revogado": "lcr",
    "expirado": "validade", "ainda_nao_valido": "validade",
    "assinatura_ed25519_invalida": "vinculo", "assinatura_p256_invalida": "vinculo", "vinculo_invalido": "vinculo",
    "id_diferente": "vinculo", "pacote_malformado": "vinculo",
}


class MensagemDescartada(Exception):
    """Mensagem descartada por uma das verificações.

    `codigo` é o código da tabela do §7.2, `motivo` o texto mostrado ao usuário e `detalhe` o
    detalhe técnico (só para o log; nunca texto de mensagem nem chave).
    """

    def __init__(self, codigo: str, motivo: str, detalhe: str = ""):
        super().__init__(motivo)
        self.codigo = codigo
        self.motivo = motivo
        self.detalhe = detalhe


def _inteiro(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def validar_forma_envelope(env) -> tuple:
    """Verificação 0: campos exatos, tipos e tamanhos. Devolve (cabecalho, nonce, cifrado, assinatura) em bytes."""
    try:
        if not isinstance(env, dict) or set(env) != _CAMPOS_ENVELOPE:
            raise ValueError("campos do envelope")
        c = env["cabecalho"]
        if not isinstance(c, dict) or set(c) != _CAMPOS_CABECALHO:
            raise ValueError("campos do cabeçalho")
        if not _inteiro(c["versao"]) or c["versao"] != 1:
            raise ValueError("versão")
        for k in ("de", "para"):
            if not isinstance(c[k], str) or not _ID_RE.fullmatch(c[k]):
                raise ValueError(k)
        if not isinstance(c["id"], str) or not _HEX32.fullmatch(c["id"]):
            raise ValueError("id")
        if not _inteiro(c["momento"]) or c["momento"] < 0:
            raise ValueError("momento")
        if len(b64d(c["efemera_pub"])) != 32 or len(b64d(c["sal"])) != 16:
            raise ValueError("efêmera ou sal")
        nonce, cifrado, assinatura = b64d(env["nonce"]), b64d(env["cifrado"]), b64d(env["assinatura"])
        if len(nonce) != 12 or len(assinatura) != 64 or not 16 <= len(cifrado) <= MAX_TEXTO + 16:
            raise ValueError("tamanhos")
    except (ValueError, TypeError, KeyError) as e:
        raise MensagemDescartada("malformado", "mensagem malformada", f"forma inválida: {e}") from None
    return c, nonce, cifrado, assinatura


def abrir_envelope(env, usuario: str, chaves: dict, estado: dict, resolver_pacote, agora: dt.datetime) -> str:
    """Executa as verificações 0 a 6, nesta ordem; a primeira falha levanta `MensagemDescartada`.

    `resolver_pacote(de)` busca o pacote do remetente e o valida por inteiro (LCR, cadeia, validade, EKU,
    CN = id, assinaturas e vínculo), levantando `pki.ErroPki`; a chave fixada é decidida aqui.
    Só quando as 6 passam o `estado` é alterado (id recebido, fixação do primeiro contato, histórico).
    """
    import pki

    # 0. forma
    cab, nonce, cifrado, assinatura = validar_forma_envelope(env)
    de, id_msg = cab["de"], cab["id"]
    # 1. destinatário
    if cab["para"] != usuario:
        raise MensagemDescartada("destinatario_nao_confere", "destinatário não confere",
                                 f"para={cab['para']!r}, usuário={usuario!r}")
    # 2. pacote do remetente: busca, LCR, cadeia, validade, vínculo e chave fixada
    def pacote_invalido(sub, detalhe):
        return MensagemDescartada("pacote_remetente_invalido", f"pacote do remetente inválido ({sub})", detalhe)

    try:
        pacote = resolver_pacote(de)
    except pki.ErroPki as e:
        raise pacote_invalido(_SUBCAUSA.get(e.causa, "cadeia"), f"{e.causa}: {e.detalhe}") from None
    corpo = pacote["corpo"]
    imp = impressao(pacote)
    fixada = estado["fixados"].get(de)
    if fixada is not None and fixada != imp:
        raise pacote_invalido("chave_alterada", f"impressão fixada {fixada} difere da atual {imp}")
    # 3. assinatura Ed25519 sobre cab ‖ nonce ‖ cifrado, ANTES de decifrar
    try:
        ed25519.Ed25519PublicKey.from_public_bytes(b64d(corpo["ed25519_pub"])).verify(
            assinatura, canonizar(cab) + nonce + cifrado)
    except (InvalidSignature, ValueError):
        raise MensagemDescartada("assinatura_invalida", "assinatura inválida",
                                 "Ed25519 não confere com a chave do pacote do remetente") from None
    # 4. janela de tempo
    try:
        momento = dt.datetime.fromtimestamp(cab["momento"], dt.timezone.utc)
    except (OverflowError, OSError, ValueError):
        momento = None  # carimbo absurdo: fora da janela
    if momento is None or momento < agora - JANELA_PASSADO or momento > agora + JANELA_FUTURO:
        raise MensagemDescartada("fora_da_janela", "mensagem fora da janela de tempo",
                                 f"momento={cab['momento']}, agora={int(agora.timestamp())}")
    # 5. repetição
    if id_msg in estado["ids_recebidos"]:
        raise MensagemDescartada("mensagem_repetida", "mensagem repetida", f"id {id_msg} já registrado")
    # 6. decifragem (AAD = cabeçalho canônico); a chave derivada é zerada ao fim
    chave = None
    try:
        efemera = x25519.X25519PublicKey.from_public_bytes(b64d(cab["efemera_pub"]))
        chave = derivar_chave_mensagem(chaves["x25519"].exchange(efemera), b64d(cab["sal"]), de, usuario)
        texto = AESGCM(bytes(chave)).decrypt(nonce, cifrado, canonizar(cab)).decode("utf-8")
    except (InvalidTag, ValueError):
        raise MensagemDescartada("decifragem_falhou", "não foi possível decifrar",
                                 "AES-GCM não autenticou (ou texto não é UTF-8)") from None
    finally:
        if chave is not None:
            for i in range(len(chave)):                     # melhor esforço (AC-012.3)
                chave[i] = 0
    # aceita: só agora o estado muda
    estado["ids_recebidos"].append(id_msg)
    estado["fixados"].setdefault(de, imp)
    estado["historico"].append({"id": id_msg, "de": de, "momento": cab["momento"], "texto": texto})
    return texto
