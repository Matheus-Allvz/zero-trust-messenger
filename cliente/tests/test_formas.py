"""Testes diretos de `validar_forma_pacote`, `verificar_assinaturas_pacote` e `validar_forma_envelope` (AC-015.8).

Antes só eram exercitadas de passagem por `validar_pacote` e `abrir_envelope`; aqui cada uma tem os seus casos:
o aceitável, cada campo faltando ou sobrando, tipos e tamanhos errados, e (para as assinaturas) cada
assinatura adulterada com o código de erro certo.
"""
import base64
import copy
import datetime as dt
import os
import sys

import pytest
from cryptography import x509

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import cripto  # noqa: E402
from cripto import MensagemDescartada, b64e, gerar_chaves, montar_envelope, montar_pacote  # noqa: E402
from pki import ErroPki  # noqa: E402
from test_pki import AGORA, PEM, Pki  # noqa: E402


@pytest.fixture(scope="module")
def icp():
    return Pki()


def _usuario(icp, id_):
    chaves = gerar_chaves()
    cert_pem = icp.folha(id_, chaves["p256"]).public_bytes(PEM).decode()
    return chaves, cert_pem, montar_pacote(id_, chaves, cert_pem, AGORA)


@pytest.fixture(scope="module")
def alice(icp):
    return _usuario(icp, "alice")


@pytest.fixture(scope="module")
def bruno(icp):
    return _usuario(icp, "bruno")


@pytest.fixture(scope="module")
def envelope(alice, bruno):
    return montar_envelope("alice", "bruno", "oi bruno", alice[0], bruno[2], AGORA)


def _b64_de(n_bytes):
    return base64.b64encode(os.urandom(n_bytes)).decode()


# ------------------------------------------------------------------ validar_forma_pacote

def test_AC_015_8_forma_do_pacote_valido_devolve_o_corpo(alice):
    pacote = alice[2]
    assert cripto.validar_forma_pacote(pacote) is pacote["corpo"]


@pytest.mark.parametrize("mexer", [
    lambda p: p.pop("assinatura_p256"),
    lambda p: p.update(extra="x"),
    lambda p: p["corpo"].pop("x25519_pub"),
    lambda p: p["corpo"].update(extra="x"),
    lambda p: p["corpo"].update(tipo="outro"),
    lambda p: p["corpo"].update(versao=2),
    lambda p: p["corpo"].update(versao=True),
    lambda p: p["corpo"].update(versao="1"),
    lambda p: p["corpo"].update(id="Alice"),
    lambda p: p["corpo"].update(id=""),
    lambda p: p["corpo"].update(id=7),
    lambda p: p["corpo"].update(ed25519_pub=_b64_de(31)),
    lambda p: p["corpo"].update(x25519_pub=_b64_de(33)),
    lambda p: p["corpo"].update(x25519_pub="não é base64!"),
    lambda p: p["corpo"].update(certificado_pem="texto qualquer"),
    lambda p: p["corpo"].update(certificado_pem=None),
    lambda p: p["corpo"].update(publicado_em="2026-12-01"),
    lambda p: p["corpo"].update(publicado_em="2026-13-45T25:61:61Z"),
    lambda p: p.update(assinatura_ed25519=_b64_de(63)),
    lambda p: p.update(assinatura_p256=""),
])
def test_AC_015_8_forma_do_pacote_malformado_e_recusada(alice, mexer):
    pacote = copy.deepcopy(alice[2])
    mexer(pacote)
    with pytest.raises(ErroPki) as e:
        cripto.validar_forma_pacote(pacote)
    assert e.value.causa == "pacote_malformado"


@pytest.mark.parametrize("lixo", [None, [], "texto", 7, {}, {"corpo": {}}])
def test_AC_015_8_forma_do_pacote_que_nem_e_objeto_e_recusada(lixo):
    with pytest.raises(ErroPki) as e:
        cripto.validar_forma_pacote(lixo)
    assert e.value.causa == "pacote_malformado"


# ----------------------------------------------------------- verificar_assinaturas_pacote

def _cert(pem):
    return x509.load_pem_x509_certificate(pem.encode("utf-8"))


def test_AC_015_8_assinaturas_do_pacote_verdadeiro_conferem(alice):
    chaves, cert_pem, pacote = alice
    assert cripto.verificar_assinaturas_pacote(pacote, _cert(cert_pem)) is None


def test_AC_015_8_corpo_adulterado_reprova_a_ed25519_primeiro(alice):
    chaves, cert_pem, pacote = alice
    adulterado = copy.deepcopy(pacote)
    adulterado["corpo"]["publicado_em"] = "2030-01-01T00:00:00Z"
    with pytest.raises(ErroPki) as e:
        cripto.verificar_assinaturas_pacote(adulterado, _cert(cert_pem))
    assert e.value.causa == "assinatura_ed25519_invalida"


def test_AC_015_8_assinatura_p256_adulterada_e_recusada_com_a_ed25519_valida(alice):
    chaves, cert_pem, pacote = alice
    adulterado = copy.deepcopy(pacote)
    bruta = bytearray(base64.b64decode(adulterado["assinatura_p256"]))
    bruta[-1] ^= 1
    adulterado["assinatura_p256"] = b64e(bytes(bruta))
    with pytest.raises(ErroPki) as e:
        cripto.verificar_assinaturas_pacote(adulterado, _cert(cert_pem))
    assert e.value.causa == "assinatura_p256_invalida"


def test_AC_015_8_certificado_de_outra_chave_nao_prende_o_pacote(alice, bruno):
    """O pacote de alice com o certificado de bruno: a ECDSA não confere (vínculo com o certificado)."""
    with pytest.raises(ErroPki) as e:
        cripto.verificar_assinaturas_pacote(alice[2], _cert(bruno[1]))
    assert e.value.causa == "assinatura_p256_invalida"


# ------------------------------------------------------------------ validar_forma_envelope

def test_AC_015_8_forma_do_envelope_valido_devolve_as_partes(envelope):
    cab, nonce, cifrado, assinatura = cripto.validar_forma_envelope(envelope)
    assert cab is envelope["cabecalho"]
    assert (len(nonce), len(assinatura)) == (12, 64) and len(cifrado) >= 16


@pytest.mark.parametrize("mexer", [
    lambda e: e.pop("assinatura"),
    lambda e: e.update(extra="x"),
    lambda e: e["cabecalho"].pop("sal"),
    lambda e: e["cabecalho"].update(extra="x"),
    lambda e: e["cabecalho"].update(versao=2),
    lambda e: e["cabecalho"].update(versao=True),
    lambda e: e["cabecalho"].update(de="Alice"),
    lambda e: e["cabecalho"].update(para=""),
    lambda e: e["cabecalho"].update(id="xyz"),
    lambda e: e["cabecalho"].update(id="A" * 32),
    lambda e: e["cabecalho"].update(momento=-1),
    lambda e: e["cabecalho"].update(momento=True),
    lambda e: e["cabecalho"].update(momento="123"),
    lambda e: e["cabecalho"].update(efemera_pub=_b64_de(31)),
    lambda e: e["cabecalho"].update(sal=_b64_de(15)),
    lambda e: e.update(nonce=_b64_de(11)),
    lambda e: e.update(nonce=_b64_de(13)),
    lambda e: e.update(assinatura=_b64_de(63)),
    lambda e: e.update(cifrado=_b64_de(15)),
    lambda e: e.update(cifrado=_b64_de(8 * 1024 + 17)),
    lambda e: e.update(cifrado="não é base64!"),
])
def test_AC_015_8_forma_do_envelope_malformado_e_descartado_como_malformado(envelope, mexer):
    env = copy.deepcopy(envelope)
    mexer(env)
    with pytest.raises(MensagemDescartada) as e:
        cripto.validar_forma_envelope(env)
    assert e.value.codigo == "malformado"


@pytest.mark.parametrize("lixo", [None, [], "texto", 7, {}, {"cabecalho": {}}])
def test_AC_015_8_forma_do_envelope_que_nem_e_objeto_e_descartado(lixo):
    with pytest.raises(MensagemDescartada) as e:
        cripto.validar_forma_envelope(lixo)
    assert e.value.codigo == "malformado"


def test_AC_015_8_limites_do_cifrado_no_envelope_sao_aceitos(envelope):
    """Os limites exatos (16 B e 8 KiB + 16 B) passam; um byte fora, não (cada um já testado acima)."""
    for n in (16, 8 * 1024 + 16):
        env = copy.deepcopy(envelope)
        env["cifrado"] = _b64_de(n)
        assert len(cripto.validar_forma_envelope(env)[2]) == n
