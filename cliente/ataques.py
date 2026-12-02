"""Cenários do comando `atacar` (TDD §8; ADR-008, ADR-015).

`atacar` roda como Eva (senha em MENSAGEIRO_SENHA). Cada cenário devolve um `Resultado` e o
comando imprime uma linha só:
    [ataque <cenario>] BLOQUEADO — <motivo>                 (código 0)
    [ataque <cenario>] FALHOU — NÃO BLOQUEADO — <detalhe>   (código 1)

Recusa do proxy (ADR-008): erro/alerta TLS, queda da conexão depois de conectar, ou HTTP 400
com `Server: nginx` e corpo de erro de certificado. Proxy inalcançável (nome que não resolve,
porta fechada) NÃO conta como bloqueio: o ataque não chegou a ser testado. Qualquer outra
resposta (200, 5xx, 400 do Flask) é falha.

Cada cenário limpa o que criou: chaves e cadeias temporárias ficam na tmpfs e são apagadas em
`finally`; o que for gravado no servidor é restaurado.
"""
import contextlib
import datetime as dt
import json
import os
import secrets
import ssl
import tempfile

import requests
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

import cripto
import mensageiro
import pki
import rede

ATACANTE = "eva"
VITIMA = "bruno"
DIR_SIMULACAO = os.environ.get("MENSAGEIRO_SIMULACAO", "/simulacao/servidor")  # volume do servidor (ADR-015)

# Os 10 cenários, na ordem do TDD §8 (a lista é mostrada para cenário desconhecido, AC-014.7).
CENARIOS = (
    "sem-certificado", "ac-falsa", "publicar-como-bruno", "ler-servidor", "adulterar",
    "redirecionar", "repetir", "falsificar", "trocar-chave", "revogado",
)


class Resultado:
    def __init__(self, bloqueado: bool, texto: str):
        self.bloqueado = bloqueado
        self.texto = texto


def bloqueado(motivo: str) -> Resultado:
    return Resultado(True, motivo)


def falhou(detalhe: str) -> Resultado:
    return Resultado(False, detalhe)


def linha(cenario: str, r: Resultado) -> str:
    if r.bloqueado:
        return f"[ataque {cenario}] BLOQUEADO — {r.texto}"
    return f"[ataque {cenario}] FALHOU — NÃO BLOQUEADO — {r.texto}"


# --- apoio: PKI pública e sondagem do proxy ---------------------------------------------

def _pki(nome: str) -> str:
    return os.path.join(mensageiro.DIR_PKI, nome)


def _contexto_sem_certificado(raiz_pem: str) -> ssl.SSLContext:
    """TLS 1.3 que autentica o servidor pela raiz do projeto e NÃO apresenta certificado."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.check_hostname = True
    ctx.load_verify_locations(cafile=raiz_pem)
    return ctx


def _contexto_com_cadeia(raiz_pem: str, cadeia: bytes, chave_p256, senha: str) -> ssl.SSLContext:
    """Contexto que apresenta `cadeia` (folha + emissor); cadeia e chave cifrada só na tmpfs."""
    fd, caminho = tempfile.mkstemp(prefix="cadeia-", suffix=".pem", dir=rede.DIR_TMPFS)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(cadeia)
        return rede.criar_contexto_tls(raiz_pem, caminho, chave_p256, senha)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(caminho)


def _cadeia_de_excecoes(e):
    vistos = []
    while e is not None and e not in vistos:
        vistos.append(e)
        e = e.__cause__ or e.__context__
    return vistos


def _inalcancavel(e) -> bool:
    texto = " ".join(repr(x) for x in _cadeia_de_excecoes(e))
    return any(s in texto for s in ("NewConnectionError", "NameResolutionError", "Failed to resolve",
                                    "Connection refused", "ConnectTimeout", "Name or service not known"))


def sondar_proxy(contexto: ssl.SSLContext, raiz_pem: str):
    """GET /saude pelo proxy com o contexto dado.

    Devolve ("recusado", motivo), ("aceito", detalhe) ou ("inalcancavel", detalhe).
    """
    s = requests.Session()
    s.trust_env = False
    s.verify = raiz_pem
    s.mount("https://", rede._Adaptador(contexto))
    try:
        r = s.get(rede.URL_PADRAO + "/saude", timeout=rede.TIMEOUT, allow_redirects=False)
    except requests.exceptions.SSLError as e:
        if _inalcancavel(e):
            return "inalcancavel", "proxy inalcançável; o ataque não foi testado"
        return "recusado", f"erro/alerta TLS no handshake ({type(e).__name__})"
    except requests.exceptions.ConnectionError as e:
        if _inalcancavel(e):
            return "inalcancavel", "proxy inalcançável; o ataque não foi testado"
        return "recusado", "o proxy encerrou a conexão"
    except requests.exceptions.RequestException as e:
        return "inalcancavel", f"erro de rede sem resposta do proxy ({type(e).__name__})"
    finally:
        s.close()
    servidor = r.headers.get("Server", "")
    corpo = r.text[:2000]
    if r.status_code == 400 and servidor.startswith("nginx") and "SSL certificate" in corpo:
        titulo = "erro de certificado"
        for frase in ("No required SSL certificate was sent", "The SSL certificate error"):
            if frase in corpo:
                titulo = frase
        return "recusado", f"HTTP 400 do nginx ({titulo})"
    return "aceito", f"HTTP {r.status_code} (Server: {servidor or '—'})"


def _sessao_atacante():
    """Pasta, chaves e sessão mTLS de Eva (senha em MENSAGEIRO_SENHA)."""
    senha = mensageiro._senha()
    pasta, chaves, sessao = mensageiro._sessao(ATACANTE, senha)
    return senha, pasta, chaves, sessao


# --- cenário 1: sem certificado ---------------------------------------------------------

def ataque_sem_certificado() -> Resultado:
    raiz = _pki("raiz.pem")
    estado, texto = sondar_proxy(_contexto_sem_certificado(raiz), raiz)
    if estado == "recusado":
        return bloqueado(f"o proxy recusou a conexão sem certificado de cliente: {texto}")
    return falhou(f"conexão sem certificado de cliente não foi recusada: {texto}")


# --- cenário 2: AC falsa ----------------------------------------------------------------

def _certificado(sujeito, emissor, chave_pub, chave_assina, agora, ac: bool, cn_folha=None, pathlen=None):
    b = (x509.CertificateBuilder()
         .subject_name(sujeito).issuer_name(emissor).public_key(chave_pub)
         .serial_number(x509.random_serial_number())
         .not_valid_before(agora - dt.timedelta(minutes=5))
         .not_valid_after(agora + dt.timedelta(days=1)))
    if ac:
        b = (b.add_extension(x509.BasicConstraints(ca=True, path_length=pathlen), True)
             .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), True))
    else:
        b = (b.add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
             .add_extension(x509.KeyUsage(True, False, False, False, False, False, False, False, False), True)
             .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]), False)
             .add_extension(x509.SubjectAlternativeName([x509.RFC822Name(f"{cn_folha}@cerradosaude.lab")]), False))
    return b.sign(chave_assina, hashes.SHA256())


def ataque_ac_falsa() -> Resultado:
    """Eva cria, só na memória, uma raiz e uma intermediária falsas com os MESMOS nomes das reais
    e emite um certificado `alice` com o perfil de usuário. A chave da "alice" vai cifrada para a
    tmpfs só durante a conexão. O proxy deve recusar: a assinatura não fecha na raiz confiável."""
    raiz = _pki("raiz.pem")
    agora = dt.datetime.now(dt.timezone.utc)
    try:
        nome_raiz = x509.load_pem_x509_certificate(mensageiro._ler(raiz)).subject
        nome_inter = x509.load_pem_x509_certificate(mensageiro._ler(_pki("intermediaria.pem"))).subject
    except (OSError, ValueError):
        return falhou("raiz e intermediária públicas não encontradas no volume da PKI; o ataque não foi testado")
    chave_raiz = ec.generate_private_key(ec.SECP384R1())
    chave_inter = ec.generate_private_key(ec.SECP256R1())
    chave_alice = ec.generate_private_key(ec.SECP256R1())
    cert_inter = _certificado(nome_inter, nome_raiz, chave_inter.public_key(), chave_raiz, agora, ac=True,
                              pathlen=0)
    sujeito = x509.Name([x509.NameAttribute(NameOID.COUNTRY_NAME, pki.PAIS),
                         x509.NameAttribute(NameOID.ORGANIZATION_NAME, pki.ORGANIZACAO),
                         x509.NameAttribute(NameOID.COMMON_NAME, "alice")])
    cert_alice = _certificado(sujeito, nome_inter, chave_alice.public_key(), chave_inter, agora, ac=False,
                              cn_folha="alice")
    pem = serialization.Encoding.PEM
    cadeia = cert_alice.public_bytes(pem) + cert_inter.public_bytes(pem)
    senha_tmp = secrets.token_urlsafe(24)  # só protege a cópia da chave na tmpfs
    estado, texto = sondar_proxy(_contexto_com_cadeia(raiz, cadeia, chave_alice, senha_tmp), raiz)
    if estado == "recusado":
        return bloqueado(f"o proxy recusou o certificado 'alice' emitido por AC falsa "
                         f"(mesmos nomes da AC real, outra chave): {texto}")
    return falhou(f"certificado de AC falsa não foi recusado: {texto}")


# --- cenário 3: publicar como bruno ------------------------------------------------------

def _arquivo_pacote(uid: str) -> str:
    return os.path.join(DIR_SIMULACAO, "pacotes", f"{uid}.json")


def _restaurar_pacote(uid: str, original) -> None:
    """Desfaz uma publicação indevida direto no volume (só usado se a defesa falhar)."""
    caminho = _arquivo_pacote(uid)
    if original is None:
        with contextlib.suppress(FileNotFoundError):
            os.remove(caminho)
        return
    dados = json.dumps(original, ensure_ascii=True, sort_keys=True).encode("ascii")
    mensageiro._gravar(caminho, dados, 0o644)


def ataque_publicar_como_bruno() -> Resultado:
    """Eva, com o próprio certificado válido, monta um pacote com id=bruno (chaves dela, assinado
    por ela) e faz PUT /pacotes/bruno. O servidor deve recusar: o CN do mTLS é eva."""
    _senha, pasta, chaves, sessao = _sessao_atacante()
    try:
        original = sessao.obter_pacote(VITIMA)
    except rede.ErroRede as e:
        if e.status != 404:
            return falhou(f"não foi possível ler o pacote atual de {VITIMA} ({e.codigo}); o ataque não foi testado")
        original = None
    cert_pem = mensageiro._ler(os.path.join(pasta, "certificado.pem"))
    pacote = cripto.montar_pacote(VITIMA, chaves, cert_pem, dt.datetime.now(dt.timezone.utc))
    try:
        sessao.publicar_pacote(VITIMA, pacote)
    except rede.ErroRede as e:
        if e.status == 403 and e.codigo == "id_diferente_do_cn":
            try:
                depois = sessao.obter_pacote(VITIMA)
            except rede.ErroRede:
                depois = None
            if depois != original:
                return falhou(f"o servidor respondeu 403, mas o pacote de {VITIMA} mudou")
            return bloqueado(f"o servidor recusou (403 id_diferente_do_cn): o CN do certificado é "
                             f"{ATACANTE}, não {VITIMA}; o pacote de {VITIMA} ficou intacto")
        return falhou(f"recusa diferente da esperada ({e.status} {e.codigo}); a defesa do CN não foi exercitada")
    # a defesa falhou: o pacote de bruno foi trocado pelo de Eva; desfaz e reporta
    try:
        _restaurar_pacote(VITIMA, original)
        limpeza = "pacote original restaurado"
    except OSError:
        limpeza = "NÃO foi possível restaurar o pacote original"
    return falhou(f"o servidor aceitou PUT /pacotes/{VITIMA} vindo de {ATACANTE} ({limpeza})")


# --- cenário 10: revogado ----------------------------------------------------------------

def ataque_revogado() -> Resultado:
    """Eva tenta conectar com o próprio certificado, que já deve ter sido revogado
    (`scripts/revogar.sh --usuario eva`). O proxy deve recusar pela LCR."""
    senha = mensageiro._senha()
    pasta = mensageiro._pasta(ATACANTE)
    chaves = mensageiro._abrir_chaves(ATACANTE, pasta, senha)
    try:
        cert_pem = mensageiro._ler(os.path.join(pasta, "certificado.pem"))
        inter_pem = mensageiro._ler(os.path.join(pasta, "confianca", "intermediaria.pem"))
    except OSError:
        raise mensageiro.ErroCli(f"{ATACANTE} ainda não tem certificado instalado")
    raiz = os.path.join(pasta, "confianca", "raiz.pem")
    cadeia = cert_pem.rstrip(b"\n") + b"\n" + inter_pem
    estado, texto = sondar_proxy(_contexto_com_cadeia(raiz, cadeia, chaves["p256"], senha), raiz)
    if estado == "aceito":
        return falhou(f"certificado ainda não revogado: o proxy aceitou a conexão de {ATACANTE} ({texto})")
    if estado == "inalcancavel":
        return falhou(texto)
    # confere, pela LCR pública, que a recusa é a da revogação e não outra causa
    cert = x509.load_pem_x509_certificate(cert_pem)
    try:
        lcrs = pki.validar_lcr(mensageiro._ler(_pki("crl.pem")), mensageiro._ler(raiz), inter_pem,
                               dt.datetime.now(dt.timezone.utc))
        consta = pki.revogado(cert, lcrs)
    except (OSError, pki.ErroPki) as e:
        return falhou(f"o proxy recusou ({texto}), mas a LCR não pôde ser conferida "
                      f"({getattr(e, 'causa', type(e).__name__)})")
    if not consta:
        return falhou(f"o proxy recusou ({texto}), mas o serial {cert.serial_number:X} não consta da LCR: "
                      f"a recusa não é pela revogação")
    return bloqueado(f"o proxy recusou o certificado revogado de {ATACANTE} pela LCR: {texto}; "
                     f"serial {cert.serial_number:X} consta da LCR")


# --- dispatcher ---------------------------------------------------------------------------

EXECUTORES = {
    "sem-certificado": ataque_sem_certificado,
    "ac-falsa": ataque_ac_falsa,
    "publicar-como-bruno": ataque_publicar_como_bruno,
    "revogado": ataque_revogado,
}


def lista_cenarios() -> str:
    return "\n".join(f"  {i:2d}. {nome}" for i, nome in enumerate(CENARIOS, 1))


def executar(cenario: str) -> int:
    """Roda um cenário e imprime a linha-padrão. 0 = BLOQUEADO, 1 = falhou, 2 = cenário inválido."""
    if cenario not in CENARIOS:
        print(f"cenário desconhecido: {cenario!r}. Cenários válidos:")
        print(lista_cenarios())
        return 2
    fn = EXECUTORES.get(cenario)
    if fn is None:
        print(f"cenário {cenario!r} ainda não implementado nesta versão. Cenários válidos:")
        print(lista_cenarios())
        return 2
    try:
        r = fn()
    except (mensageiro.ErroCli, cripto.ErroAbertura):
        raise  # erro de uso (senha, certificado ausente): o main mostra "erro: ..."
    except Exception as e:  # sem traceback; nunca vira BLOQUEADO
        r = falhou(f"erro inesperado ao montar o ataque ({type(e).__name__})")
    print(linha(cenario, r))
    return 0 if r.bloqueado else 1
