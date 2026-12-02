"""Criptografia do cliente do Mensageiro Seguro (T-011).

Só `cryptography` e a biblioteca padrão. Esta etapa traz: canonização (única fonte de
AAD e de bytes assinados), Base64 estrito, geração das chaves, arquivo de chaves
(`chaves.enc`, TDD §5.1) e estado local (`estado.enc`, TDD §5.5).
"""
import base64
import binascii
import json
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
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
