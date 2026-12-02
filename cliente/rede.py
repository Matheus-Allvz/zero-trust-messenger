"""Sessão HTTPS do cliente (T-013; TDD §4.7, ADR-007).

Confia só na raiz do projeto (`confianca/raiz.pem`), exige TLS 1.3 e apresenta o certificado
do usuário. A chave P-256 sai do arquivo de chaves, é exportada CIFRADA para a tmpfs
(`/dev/shm`), lida pelo contexto TLS e o arquivo é apagado em `finally`: nenhuma chave fica
em claro no disco. Uma função por rota da API.
"""
import contextlib
import os
import ssl
import tempfile

import requests
from requests.adapters import HTTPAdapter

from cripto import carregar_json, exportar_p256_cifrada

URL_PADRAO = "https://mensageiro.lab:8443"
DIR_TMPFS = "/dev/shm"
TIMEOUT = 10


class ErroRede(Exception):
    """Erro de transporte ou resposta de erro da API (`codigo` do JSON do servidor)."""

    def __init__(self, status, codigo, detalhe):
        super().__init__(f"{codigo}: {detalhe}" if status else detalhe)
        self.status = status
        self.codigo = codigo
        self.detalhe = detalhe


@contextlib.contextmanager
def chave_cifrada_em_tmpfs(chave_p256, senha: str, diretorio: str = DIR_TMPFS):
    """Grava a P-256 como PKCS#8 cifrado (modo 0600, criação exclusiva) e apaga em `finally`."""
    fd, caminho = tempfile.mkstemp(prefix="p256-", suffix=".pem", dir=diretorio)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(exportar_p256_cifrada(chave_p256, senha))
        yield caminho
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(caminho)


def criar_contexto_tls(raiz_pem: str, cadeia_pem: str, chave_p256, senha: str, diretorio_tmpfs: str = DIR_TMPFS):
    """Contexto TLS 1.3 que confia só na raiz e apresenta o certificado (folha + intermediária)."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)  # não carrega as raízes do sistema
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.check_hostname = True
    ctx.load_verify_locations(cafile=raiz_pem)
    with chave_cifrada_em_tmpfs(chave_p256, senha, diretorio_tmpfs) as arq:
        ctx.load_cert_chain(certfile=cadeia_pem, keyfile=arq, password=senha)
    return ctx


class _Adaptador(HTTPAdapter):
    def __init__(self, contexto, **kw):
        self._contexto = contexto
        super().__init__(**kw)

    def init_poolmanager(self, *args, **kwargs):
        kwargs["ssl_context"] = self._contexto
        super().init_poolmanager(*args, **kwargs)


class Sessao:
    """Cliente da API do servidor (sempre pelo proxy, em mTLS)."""

    def __init__(self, contexto, raiz_pem: str, url_base: str = URL_PADRAO, timeout: int = TIMEOUT):
        self.url = url_base.rstrip("/")
        self.timeout = timeout
        self._s = requests.Session()
        self._s.trust_env = False  # sem proxy nem CA vindos do ambiente
        # Com verify=True o requests/urllib3 carregam as CAs do sistema (certifi) no contexto:
        # apontar para a raiz do projeto a mantém como única âncora.
        self._s.verify = raiz_pem
        self._s.mount("https://", _Adaptador(contexto))

    def _pedir(self, metodo, caminho, **kw):
        try:
            r = self._s.request(metodo, self.url + caminho, timeout=self.timeout, allow_redirects=False, **kw)
        except requests.exceptions.RequestException as e:
            raise ErroRede(None, "conexao_falhou", "não foi possível conectar com segurança ao servidor") from e
        if r.status_code >= 400:
            codigo, detalhe = "erro_http", f"HTTP {r.status_code}"
            try:
                corpo = carregar_json(r.content)
                if isinstance(corpo, dict):
                    codigo = str(corpo.get("erro", codigo))
                    detalhe = str(corpo.get("detalhe", detalhe))
            except (ValueError, UnicodeDecodeError):
                pass
            raise ErroRede(r.status_code, codigo, detalhe)
        return r

    def _json(self, r):
        try:
            return carregar_json(r.content)
        except (ValueError, UnicodeDecodeError):
            raise ErroRede(r.status_code, "resposta_invalida", "resposta do servidor não é JSON válido") from None

    def saude(self):
        return self._json(self._pedir("GET", "/saude"))

    def publicar_pacote(self, id_usuario, pacote):
        return self._json(self._pedir("PUT", f"/pacotes/{id_usuario}", json=pacote))

    def diretorio(self):
        return self._json(self._pedir("GET", "/pacotes"))["usuarios"]

    def obter_pacote(self, id_usuario):
        return self._json(self._pedir("GET", f"/pacotes/{id_usuario}"))

    def lcr(self) -> bytes:
        return self._pedir("GET", "/lcr").content

    def enviar_envelope(self, envelope):
        return self._json(self._pedir("POST", "/mensagens", json=envelope))

    def listar_mensagens(self):
        return self._json(self._pedir("GET", "/mensagens"))["mensagens"]

    def apagar_mensagem(self, armazenamento_id):
        self._pedir("DELETE", f"/mensagens/{armazenamento_id}")


def abrir_sessao(diretorio_usuario: str, chave_p256, senha: str, url_base: str = URL_PADRAO,
                 diretorio_tmpfs: str = DIR_TMPFS) -> Sessao:
    """Abre a sessão a partir da pasta do usuário (TDD §4.6).

    Usa `confianca/raiz.pem` como única âncora e apresenta `certificado.pem` mais a
    intermediária (só certificados públicos) com a chave P-256 vinda do arquivo de chaves.
    """
    raiz = os.path.join(diretorio_usuario, "confianca", "raiz.pem")
    inter = os.path.join(diretorio_usuario, "confianca", "intermediaria.pem")
    cert = os.path.join(diretorio_usuario, "certificado.pem")
    with open(cert, "rb") as f1, open(inter, "rb") as f2:
        cadeia = f1.read().rstrip(b"\n") + b"\n" + f2.read()
    # a cadeia pública (folha + intermediária) vai para um arquivo temporário na tmpfs também
    fd, cadeia_pem = tempfile.mkstemp(prefix="cadeia-", suffix=".pem", dir=diretorio_tmpfs)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(cadeia)
        ctx = criar_contexto_tls(raiz, cadeia_pem, chave_p256, senha, diretorio_tmpfs)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(cadeia_pem)
    return Sessao(ctx, raiz, url_base)
