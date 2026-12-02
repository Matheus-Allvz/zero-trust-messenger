import datetime as dt
import os
import sys

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cripto  # noqa: E402
import pki  # noqa: E402
from pki import ErroPki, criar_csr, revogado, validar_cadeia, validar_lcr  # noqa: E402

AGORA = dt.datetime(2026, 12, 1, 12, 0, tzinfo=dt.timezone.utc)
PEM = serialization.Encoding.PEM


def _nome(cn, o="Rede Cerrado Saude"):
    return x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "BR"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, o),
        x509.NameAttribute(NameOID.COMMON_NAME, cn),
    ])


def _cert(sujeito, chave_pub, emissor_nome, chave_emissor, *, ca=False, pathlen=None, eku=None,
          ini=-30, fim=365, serial=None, hash_=None):
    b = (x509.CertificateBuilder().subject_name(sujeito).issuer_name(emissor_nome)
         .public_key(chave_pub).serial_number(serial or x509.random_serial_number())
         .not_valid_before(AGORA + dt.timedelta(days=ini))
         .not_valid_after(AGORA + dt.timedelta(days=fim))
         .add_extension(x509.BasicConstraints(ca=ca, path_length=pathlen), critical=True))
    if eku is not None:
        b = b.add_extension(x509.ExtendedKeyUsage(eku), critical=False)
    return b.sign(chave_emissor, hash_ or hashes.SHA256())


class Pki:
    """ICP de laboratório com o mesmo desenho da real: raiz P-384, intermediária P-256 pathlen 0."""

    def __init__(self):
        self.k_raiz = ec.generate_private_key(ec.SECP384R1())
        self.k_inter = ec.generate_private_key(ec.SECP256R1())
        self.raiz = _cert(_nome("AC Raiz"), self.k_raiz.public_key(), _nome("AC Raiz"), self.k_raiz,
                          ca=True, fim=3650, hash_=hashes.SHA384())
        self.inter = _cert(_nome("AC Inter"), self.k_inter.public_key(), _nome("AC Raiz"), self.k_raiz,
                           ca=True, pathlen=0, fim=1825, hash_=hashes.SHA384())
        self.raiz_pem = self.raiz.public_bytes(PEM)
        self.inter_pem = self.inter.public_bytes(PEM)

    def folha(self, id_, chave=None, **kw):
        chave = chave or ec.generate_private_key(ec.SECP256R1())
        kw.setdefault("eku", [ExtendedKeyUsageOID.CLIENT_AUTH])
        return _cert(_nome(id_), chave.public_key(), self.inter.subject, self.k_inter, **kw)

    def lcr(self, emissor_cert, emissor_chave, revogados=(), ini=-1, fim=30):
        b = (x509.CertificateRevocationListBuilder().issuer_name(emissor_cert.subject)
             .last_update(AGORA + dt.timedelta(days=ini)).next_update(AGORA + dt.timedelta(days=fim)))
        for serial in revogados:
            b = b.add_revoked_certificate(
                x509.RevokedCertificateBuilder().serial_number(serial)
                .revocation_date(AGORA - dt.timedelta(hours=1)).build())
        return b.sign(emissor_chave, hashes.SHA256()).public_bytes(PEM)

    def crl_pem(self, revogados_inter=(), **kw):
        return (self.lcr(self.raiz, self.k_raiz, **kw)
                + self.lcr(self.inter, self.k_inter, revogados_inter, **kw))


@pytest.fixture(scope="module")
def icp():
    return Pki()


def _ok(icp, cert, id_="alice", agora=AGORA):
    return validar_cadeia(cert.public_bytes(PEM), icp.raiz_pem, icp.inter_pem, agora, id_)


def _causa(icp, cert, id_="alice", agora=AGORA):
    with pytest.raises(ErroPki) as e:
        _ok(icp, cert, id_, agora)
    return e.value.causa


# --- CSR ---------------------------------------------------------------------------

def test_csr_so_com_dn_e_sem_extensoes():
    chave = ec.generate_private_key(ec.SECP256R1())
    csr = x509.load_pem_x509_csr(criar_csr(chave, "alice"))
    assert csr.is_signature_valid
    assert csr.subject.rfc4514_string() == "CN=alice,O=Rede Cerrado Saude,C=BR"
    assert len(csr.extensions) == 0
    assert csr.public_key().public_numbers() == chave.public_key().public_numbers()


def test_csr_recusa_chave_que_nao_e_p256_e_id_invalido():
    with pytest.raises(ValueError):
        criar_csr(ec.generate_private_key(ec.SECP384R1()), "alice")
    for ruim in ("Alice", "a|b", "a", "1abc", ""):
        with pytest.raises(ValueError):
            criar_csr(ec.generate_private_key(ec.SECP256R1()), ruim)


def test_exportar_p256_cifrada_so_abre_com_a_senha():
    chave = ec.generate_private_key(ec.SECP256R1())
    pem = pki.exportar_p256_cifrada(chave, "senha")
    assert b"ENCRYPTED PRIVATE KEY" in pem
    lida = serialization.load_pem_private_key(pem, b"senha")
    assert lida.private_numbers() == chave.private_numbers()
    with pytest.raises(ValueError):
        serialization.load_pem_private_key(pem, b"outra")
    assert pki.exportar_p256_cifrada is cripto.exportar_p256_cifrada


# --- cadeia ------------------------------------------------------------------------

def test_cadeia_valida(icp):
    folha = _ok(icp, icp.folha("alice"))
    assert folha.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value == "alice"


def test_cadeia_recusa_cn_diferente_do_id(icp):
    assert _causa(icp, icp.folha("bruno"), "alice") == "cn_diferente_do_id"


def test_cadeia_recusa_expirado_e_ainda_nao_valido(icp):
    assert _causa(icp, icp.folha("alice", ini=-400, fim=-10)) == "expirado"
    assert _causa(icp, icp.folha("alice", ini=10, fim=100)) == "ainda_nao_valido"


def test_cadeia_recusa_eku_ausente_ou_so_serverauth(icp):
    assert _causa(icp, icp.folha("alice", eku=None)) == "eku_ausente"
    assert _causa(icp, icp.folha("alice", eku=[ExtendedKeyUsageOID.SERVER_AUTH])) == "eku_invalido"


def test_cadeia_recusa_folha_ca(icp):
    assert _causa(icp, icp.folha("alice", ca=True)) == "folha_e_ca"


def test_cadeia_recusa_folha_de_outra_ac(icp):
    outra = Pki()
    # folha da outra AC contra a nossa raiz/intermediária
    with pytest.raises(ErroPki) as e:
        validar_cadeia(outra.folha("alice").public_bytes(PEM), icp.raiz_pem, icp.inter_pem, AGORA, "alice")
    assert e.value.causa == "emissor_invalido"


def test_cadeia_recusa_folha_emitida_pela_raiz_sem_intermediaria(icp):
    folha = _cert(_nome("alice"), ec.generate_private_key(ec.SECP256R1()).public_key(), icp.raiz.subject,
                  icp.k_raiz, eku=[ExtendedKeyUsageOID.CLIENT_AUTH], hash_=hashes.SHA384())
    assert _causa(icp, folha) == "emissor_invalido"


def test_cadeia_recusa_folha_com_nome_do_emissor_mas_assinada_por_outra_chave(icp):
    falsa = _cert(_nome("alice"), ec.generate_private_key(ec.SECP256R1()).public_key(), icp.inter.subject,
                  ec.generate_private_key(ec.SECP256R1()), eku=[ExtendedKeyUsageOID.CLIENT_AUTH])
    assert _causa(icp, falsa) == "emissor_invalido"


def test_cadeia_recusa_pathlen_diferente_de_zero_e_inter_nao_ca(icp):
    k = ec.generate_private_key(ec.SECP256R1())
    for kw, causa in (({"ca": True, "pathlen": 1}, "pathlen_invalido"), ({"ca": True}, "pathlen_invalido"),
                      ({"ca": False}, "intermediaria_nao_e_ca")):
        inter = _cert(_nome("AC Inter"), k.public_key(), icp.raiz.subject, icp.k_raiz,
                      hash_=hashes.SHA384(), **kw)
        folha = _cert(_nome("alice"), k.public_key(), inter.subject, k,
                      eku=[ExtendedKeyUsageOID.CLIENT_AUTH])
        with pytest.raises(ErroPki) as e:
            validar_cadeia(folha.public_bytes(PEM), icp.raiz_pem, inter.public_bytes(PEM), AGORA, "alice")
        assert e.value.causa == causa


def test_cadeia_recusa_intermediaria_expirada_e_raiz_nao_autoassinada(icp):
    k = ec.generate_private_key(ec.SECP256R1())
    inter = _cert(_nome("AC Inter"), k.public_key(), icp.raiz.subject, icp.k_raiz, ca=True, pathlen=0,
                  ini=-100, fim=-1, hash_=hashes.SHA384())
    folha = _cert(_nome("alice"), k.public_key(), inter.subject, k, eku=[ExtendedKeyUsageOID.CLIENT_AUTH])
    with pytest.raises(ErroPki) as e:
        validar_cadeia(folha.public_bytes(PEM), icp.raiz_pem, inter.public_bytes(PEM), AGORA, "alice")
    assert e.value.causa == "expirado"
    # "raiz" que na verdade é a intermediária (não é autoassinada)
    with pytest.raises(ErroPki) as e:
        validar_cadeia(icp.folha("alice").public_bytes(PEM), icp.inter_pem, icp.inter_pem, AGORA, "alice")
    assert e.value.causa == "emissor_invalido"


def test_cadeia_recusa_pem_ilegivel(icp):
    with pytest.raises(ErroPki) as e:
        validar_cadeia(b"lixo", icp.raiz_pem, icp.inter_pem, AGORA, "alice")
    assert e.value.causa == "certificado_ilegivel"


# --- LCR e revogação ---------------------------------------------------------------

def test_lcr_valida_devolve_as_duas(icp):
    lcrs = validar_lcr(icp.crl_pem(), icp.raiz_pem, icp.inter_pem, AGORA)
    assert len(lcrs) == 2


def test_lcr_vencida_e_erro(icp):
    with pytest.raises(ErroPki) as e:
        validar_lcr(icp.crl_pem(), icp.raiz_pem, icp.inter_pem, AGORA + dt.timedelta(days=31))
    assert e.value.causa == "lcr_vencida"
    # só a da intermediária vencida
    mista = icp.lcr(icp.raiz, icp.k_raiz) + icp.lcr(icp.inter, icp.k_inter, fim=0)
    with pytest.raises(ErroPki) as e:
        validar_lcr(mista, icp.raiz_pem, icp.inter_pem, AGORA + dt.timedelta(seconds=1))
    assert e.value.causa == "lcr_vencida"


def test_lcr_assinatura_invalida_incompleta_ilegivel_e_emissor_desconhecido(icp):
    falsa = icp.lcr(icp.inter, ec.generate_private_key(ec.SECP256R1()))
    with pytest.raises(ErroPki) as e:
        validar_lcr(icp.lcr(icp.raiz, icp.k_raiz) + falsa, icp.raiz_pem, icp.inter_pem, AGORA)
    assert e.value.causa == "lcr_assinatura_invalida"
    with pytest.raises(ErroPki) as e:
        validar_lcr(icp.lcr(icp.inter, icp.k_inter), icp.raiz_pem, icp.inter_pem, AGORA)
    assert e.value.causa == "lcr_incompleta"
    with pytest.raises(ErroPki) as e:
        validar_lcr(b"nada", icp.raiz_pem, icp.inter_pem, AGORA)
    assert e.value.causa == "lcr_ilegivel"
    # AC homônima com outras chaves: o nome confere, a assinatura não
    outra = Pki()
    with pytest.raises(ErroPki) as e:
        validar_lcr(outra.crl_pem(), icp.raiz_pem, icp.inter_pem, AGORA)
    assert e.value.causa == "lcr_assinatura_invalida"
    # AC com nome diferente: emissor desconhecido
    k = ec.generate_private_key(ec.SECP256R1())
    estranha = _cert(_nome("AC Estranha"), k.public_key(), _nome("AC Estranha"), k, ca=True)
    with pytest.raises(ErroPki) as e:
        validar_lcr(icp.lcr(estranha, k), icp.raiz_pem, icp.inter_pem, AGORA)
    assert e.value.causa == "lcr_emissor_desconhecido"


def test_revogado_por_serial_e_emissor(icp):
    alice, bruno = icp.folha("alice"), icp.folha("bruno")
    lcrs = validar_lcr(icp.crl_pem([alice.serial_number]), icp.raiz_pem, icp.inter_pem, AGORA)
    assert revogado(alice, lcrs) is True
    assert revogado(bruno, lcrs) is False


def test_revogado_exige_o_mesmo_emissor(icp):
    # mesmo serial na LCR da raiz não revoga uma folha da intermediária
    alice = icp.folha("alice")
    crl = icp.lcr(icp.raiz, icp.k_raiz, [alice.serial_number]) + icp.lcr(icp.inter, icp.k_inter)
    lcrs = validar_lcr(crl, icp.raiz_pem, icp.inter_pem, AGORA)
    assert revogado(alice, lcrs) is False
    assert revogado(icp.inter, lcrs) is False
