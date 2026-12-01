import os
import sys

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cripto  # noqa: E402
from cripto import (  # noqa: E402
    ErroAbertura,
    abrir_arquivo_chaves,
    abrir_estado,
    b64d,
    canonizar,
    cifrar_arquivo_chaves,
    cifrar_estado,
    gerar_chaves,
    carregar_json,
)

MSG = "Não foi possível abrir as chaves."


@pytest.fixture(scope="module")
def chaves():
    return gerar_chaves()


@pytest.fixture(scope="module")
def blob(chaves):
    return cifrar_arquivo_chaves("alice", "senha-forte", chaves)


def _independente(blob, senha, aad):
    """Abre o arquivo sem usar cripto.py, só com os parâmetros do TDD §5.1."""
    sal, nonce, cifrado = blob[1:17], blob[17:29], blob[29:]
    chave = Scrypt(salt=sal, length=32, n=2 ** 15, r=8, p=1).derive(senha.encode())
    return AESGCM(chave).decrypt(nonce, cifrado, aad)


def test_roundtrip_devolve_as_mesmas_chaves(chaves, blob):
    lidas = abrir_arquivo_chaves("alice", "senha-forte", blob)
    for nome in ("p256", "ed25519", "x25519"):
        assert cripto._der(lidas[nome]) == cripto._der(chaves[nome])


def test_AC_007_3_aes256_gcm(blob):
    # Abrir por fora com AES-256 (chave de 32 B) e GCM prova o algoritmo e o tamanho da chave.
    claro = _independente(blob, "senha-forte", b"alice")
    obj = carregar_json(claro)
    assert set(obj) == {"p256", "ed25519", "x25519"}
    assert blob[0] == 1  # versão
    assert len(blob) == 1 + 16 + 12 + len(claro) + 16  # etiqueta GCM de 16 B


def test_AC_007_4_scrypt_n15_r8_p1(blob):
    # _independente usa exatamente n=2^15, r=8, p=1; com outro parâmetro não abriria.
    assert _independente(blob, "senha-forte", b"alice")
    for n, r, p in ((2 ** 14, 8, 1), (2 ** 15, 4, 1), (2 ** 15, 8, 2)):
        chave = Scrypt(salt=blob[1:17], length=32, n=n, r=r, p=p).derive(b"senha-forte")
        with pytest.raises(Exception):
            AESGCM(chave).decrypt(blob[17:29], blob[29:], b"alice")
    assert (cripto.SCRYPT_N, cripto.SCRYPT_R, cripto.SCRYPT_P) == (2 ** 15, 8, 1)


def test_AC_007_5_sal_16_bytes_aleatorios(chaves):
    a = cifrar_arquivo_chaves("alice", "s", chaves)
    b = cifrar_arquivo_chaves("alice", "s", chaves)
    assert len(a[1:17]) == 16 and a[1:17] != b[1:17]
    assert a[17:29] != b[17:29]  # nonce de 12 B novo a cada gravação


def test_AC_007_6_id_como_aad(blob):
    assert _independente(blob, "senha-forte", b"alice")
    with pytest.raises(Exception):
        _independente(blob, "senha-forte", b"bruno")
    with pytest.raises(ErroAbertura):
        abrir_arquivo_chaves("bruno", "senha-forte", blob)


def test_AC_007_7_sem_trecho_legivel(blob, chaves):
    for pedaco in (b"p256", b"ed25519", b"x25519", b"PRIVATE", b"alice", b'{"'):
        assert pedaco not in blob


def _corrompido(blob, pos):
    ruim = bytearray(blob)
    ruim[pos] ^= 0x01
    return bytes(ruim)


def test_AC_007_8_mesma_mensagem_em_todas_as_falhas(blob):
    casos = [
        ("alice", "senha-errada", blob),                      # senha errada
        ("alice", "senha-forte", None),                       # arquivo ausente
        ("alice", "senha-forte", b""),                        # vazio
        ("alice", "senha-forte", blob[:20]),                  # truncado
        ("alice", "senha-forte", _corrompido(blob, 0)),       # versão
        ("alice", "senha-forte", _corrompido(blob, 5)),       # sal
        ("alice", "senha-forte", _corrompido(blob, 20)),      # nonce
        ("alice", "senha-forte", _corrompido(blob, 40)),      # cifrado
        ("alice", "senha-forte", _corrompido(blob, len(blob) - 1)),  # etiqueta
        ("bruno", "senha-forte", blob),                       # id trocado
    ]
    mensagens = set()
    for id_, senha, dados in casos:
        with pytest.raises(ErroAbertura) as e:
            abrir_arquivo_chaves(id_, senha, dados)
        mensagens.add(str(e.value))
    assert mensagens == {MSG}


def test_conteudo_inesperado_tambem_vira_erro_unico(chaves):
    for obj in ({"p256": "AA=="}, {"p256": "x", "ed25519": "y", "x25519": "z"}):
        claro = canonizar(obj)
        blob = cripto._cifrar_container("s", b"alice", claro)
        with pytest.raises(ErroAbertura) as e:
            abrir_arquivo_chaves("alice", "s", blob)
        assert str(e.value) == MSG


def test_chave_de_tipo_trocado_e_recusada(chaves):
    # x25519 no lugar da ed25519 (PKCS#8 válido, tipo errado)
    claro = canonizar({
        "p256": cripto.b64e(cripto._der(chaves["p256"])),
        "ed25519": cripto.b64e(cripto._der(chaves["x25519"])),
        "x25519": cripto.b64e(cripto._der(chaves["x25519"])),
    })
    blob = cripto._cifrar_container("s", b"alice", claro)
    with pytest.raises(ErroAbertura):
        abrir_arquivo_chaves("alice", "s", blob)


def test_estado_roundtrip_e_aad_proprio():
    estado = {"ids_recebidos": ["ab" * 16], "fixados": {"bruno": "cd" * 32}, "historico": []}
    blob = cifrar_estado("alice", "senha", estado)
    assert abrir_estado("alice", "senha", blob) == estado
    # AAD do estado = mensageiro-v1|estado|<id>
    claro = _independente(blob, "senha", b"mensageiro-v1|estado|alice")
    assert carregar_json(claro) == estado
    for id_, senha, dados in (("bruno", "senha", blob), ("alice", "outra", blob), ("alice", "senha", None)):
        with pytest.raises(ErroAbertura) as e:
            abrir_estado(id_, senha, dados)
        assert str(e.value) == MSG


def test_estado_nao_abre_como_chaves_e_vice_versa(chaves):
    estado = cifrar_estado("alice", "s", {"historico": []})
    with pytest.raises(ErroAbertura):
        abrir_arquivo_chaves("alice", "s", estado)
    with pytest.raises(ErroAbertura):
        abrir_estado("alice", "s", cifrar_arquivo_chaves("alice", "s", chaves))
