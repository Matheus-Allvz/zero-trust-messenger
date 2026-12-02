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

Cenários de mensagem (4 a 9): é um harness de demonstração (TDD §8). A mensagem legítima de
Alice a Bruno e a visão de Bruno usam as bibliotecas do cliente com as senhas das vítimas em
MENSAGEIRO_SENHA_ALICE e MENSAGEIRO_SENHA_BRUNO; o ataque em si é o que Eva faz no volume do
servidor (`/simulacao/servidor`, ADR-015) ou com o próprio certificado. A "visão de Bruno" roda
o mesmo código do `receber` (`processar_caixa`), só sobre os itens criados pelo cenário, e o
`estado.enc` das vítimas é restaurado ao fim.
"""
import base64
import contextlib
import datetime as dt
import json
import os
import secrets
import ssl
import sys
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
    """A exceção e as que ela embrulha (__cause__/__context__, `.reason` do urllib3 e exceções em args)."""
    vistos, pendentes = [], [e]
    while pendentes:
        x = pendentes.pop()
        if x is None or not isinstance(x, BaseException) or any(x is v for v in vistos):
            continue
        vistos.append(x)
        pendentes += [x.__cause__, x.__context__, getattr(x, "reason", None)]
        pendentes += [a for a in x.args if isinstance(a, BaseException)]
    return vistos


def _inalcancavel(e) -> bool:
    texto = " ".join(repr(x) for x in _cadeia_de_excecoes(e))
    return any(s in texto for s in ("NewConnectionError", "NameResolutionError", "Failed to resolve",
                                    "Connection refused", "ConnectTimeout", "Name or service not known"))


def _cliente_nao_validou(e) -> bool:
    """Falha do PRÓPRIO cliente ao validar o certificado do proxy (raiz errada, nome que não confere).

    Não é recusa do proxy: o ataque nem chegou a ser apresentado (evita BLOQUEADO falso)."""
    cadeia = _cadeia_de_excecoes(e)
    texto = " ".join(repr(x) for x in cadeia)
    return (any(isinstance(x, ssl.SSLCertVerificationError) for x in cadeia)
            or any(s in texto for s in ("CERTIFICATE_VERIFY_FAILED", "certificate verify failed",
                                        "Hostname mismatch")))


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
    except requests.exceptions.ConnectionError as e:  # inclui SSLError
        if _inalcancavel(e):
            return "inalcancavel", "proxy inalcançável; o ataque não foi testado"
        if _cliente_nao_validou(e):
            return "inalcancavel", "o cliente não validou o certificado do proxy; o ataque não foi testado"
        if isinstance(e, requests.exceptions.SSLError):
            return "recusado", f"erro/alerta TLS no handshake ({type(e).__name__})"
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
    if estado == "inalcancavel":
        return falhou(texto)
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
    if estado == "inalcancavel":
        return falhou(texto)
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


# --- apoio dos cenários de mensagem (4 a 9) ----------------------------------------------

REMETENTE = "alice"


class FixtureFalhou(Exception):
    """A montagem do cenário falhou (não é bloqueio): vira FALHOU com o motivo."""


def _senha_vitima(uid: str) -> str:
    nome = f"MENSAGEIRO_SENHA_{uid.upper()}"
    senha = os.environ.get(nome)
    if not senha:
        raise mensageiro.ErroCli(f"defina {nome} (senha de {uid} para o harness do cenário)")
    return senha


def _agora():
    return dt.datetime.now(dt.timezone.utc)


def _caminho_item(uid: str, armazenamento_id: str) -> str:
    return os.path.join(DIR_SIMULACAO, "caixas", uid, f"{armazenamento_id}.json")


def _ler_item(caminho: str) -> dict:
    with open(caminho, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def _gravar_item(caminho: str, registro: dict) -> None:
    """Grava no volume como o servidor grava (JSON ASCII, chaves ordenadas)."""
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    dados = json.dumps(registro, ensure_ascii=True, sort_keys=True).encode("ascii")
    mensageiro._gravar(caminho, dados, 0o644)


class _Limpeza:
    """Arquivos criados no volume e `estado.enc` das vítimas: tudo volta ao que era no fim.

    O estado é restaurado regravando o conteúdo de antes: uma mudança feita por outro processo
    durante o cenário se perde (aceitável num harness de demonstração, que roda sozinho)."""

    def __init__(self):
        self.arquivos = []
        self.estados = {}

    def criado(self, caminho: str) -> str:
        self.arquivos.append(caminho)
        return caminho

    def preservar_estado(self, uid: str) -> None:
        caminho = os.path.join(mensageiro.DIR_DADOS, uid, "estado.enc")
        if caminho not in self.estados:
            try:
                self.estados[caminho] = mensageiro._ler(caminho)
            except FileNotFoundError:
                self.estados[caminho] = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for caminho in self.arquivos:
            with contextlib.suppress(FileNotFoundError):
                os.remove(caminho)
        for caminho, dados in self.estados.items():
            if dados is None:
                with contextlib.suppress(FileNotFoundError):
                    os.remove(caminho)
            else:
                mensageiro._gravar(caminho, dados)
        return False


def _fixture(limpeza: _Limpeza, texto: str) -> str:
    """Alice envia `texto` a Bruno pelo fluxo real de `enviar` (TOFU, cadeia, LCR, cifra, POST).

    Devolve o `armazenamento_id`; o arquivo no volume é apagado no fim do cenário.
    """
    senha = _senha_vitima(REMETENTE)
    limpeza.preservar_estado(REMETENTE)
    pasta, chaves, sessao = mensageiro._sessao(REMETENTE, senha)
    estado = mensageiro.carregar_estado(pasta, REMETENTE, senha)
    raiz = mensageiro._ler(os.path.join(pasta, "confianca", "raiz.pem"))
    inter = mensageiro._ler(os.path.join(pasta, "confianca", "intermediaria.pem"))
    try:
        r = mensageiro.enviar_mensagem(sessao, REMETENTE, VITIMA, texto, chaves, estado, raiz, inter, _agora(),
                                       ao_fixar=lambda e: mensageiro.salvar_estado(pasta, REMETENTE, senha, e))
    except (mensageiro.ErroEnvio, rede.ErroRede) as e:
        raise FixtureFalhou(f"a mensagem legítima de {REMETENTE} a {VITIMA} não pôde ser enviada ({e})") from None
    aid = r["resposta"]["armazenamento_id"]
    limpeza.criado(_caminho_item(VITIMA, aid))
    return aid


def _receber_itens(limpeza: _Limpeza, uid: str, senha: str, aids) -> list:
    """Visão do destinatário: o mesmo processamento do `receber`, só sobre os itens do cenário.

    Devolve, na ordem de `aids`, ("ok", ...) ou ("descartada", MensagemDescartada, ...); grava o
    estado (restaurado no fim do cenário) e apaga os itens processados pelo `armazenamento_id`.
    """
    limpeza.preservar_estado(uid)
    pasta, chaves, sessao = mensageiro._sessao(uid, senha)
    estado = mensageiro.carregar_estado(pasta, uid, senha)
    raiz = mensageiro._ler(os.path.join(pasta, "confianca", "raiz.pem"))
    inter = mensageiro._ler(os.path.join(pasta, "confianca", "intermediaria.pem"))
    agora = _agora()
    por_id = {i.get("armazenamento_id"): i for i in sessao.listar_mensagens() if isinstance(i, dict)}
    faltam = [a for a in aids if a not in por_id]
    if faltam:
        raise FixtureFalhou(f"item {faltam[0]} não apareceu na caixa de {uid}")
    itens = [por_id[a] for a in aids]
    resultados, ids = mensageiro.processar_caixa(itens, uid, chaves, estado,
                                                 mensageiro._resolvedor(sessao, raiz, inter, agora), agora)
    mensageiro.salvar_estado(pasta, uid, senha, estado)
    for aid in ids:
        with contextlib.suppress(rede.ErroRede):
            sessao.apagar_mensagem(aid)
    return resultados


def _codigo(resultado) -> str:
    return "aceita" if resultado[0] == "ok" else resultado[1].codigo


def _isca() -> str:
    return f"isca-{secrets.token_hex(10)}"


def _executar_mensagem(fn) -> Resultado:
    """Roda um cenário de mensagem com limpeza garantida; falha de montagem vira FALHOU."""
    with _Limpeza() as limpeza:
        try:
            return fn(limpeza)
        except FixtureFalhou as e:
            return falhou(f"montagem do cenário falhou, nada foi testado: {e}")


# --- cenário 4: ler o servidor -----------------------------------------------------------

def _variantes_base64(isca: bytes):
    """Trechos de Base64 (padrão e URL) que aparecem quando `isca` é codificada em qualquer alinhamento."""
    trechos = set()
    for k in range(3):                           # k = posição da isca dentro do grupo de 3 bytes
        for codificar in (base64.b64encode, base64.urlsafe_b64encode):
            enc = codificar(b"\0" * k + isca + b"\0\0").decode("ascii")
            # o caractere i cobre os bits [6i, 6i+6): fica só os que caem inteiros dentro da isca
            inicio = -(-8 * k // 6)
            fim = (8 * (k + len(isca))) // 6
            trechos.add(enc[inicio:fim])
    return {t for t in trechos if len(t) >= 12}


def _cenario_ler_servidor(limpeza: _Limpeza) -> Resultado:
    isca = _isca()
    aid = _fixture(limpeza, isca)
    alvo = _caminho_item(VITIMA, aid)
    agulhas = {"texto-isca em UTF-8": [isca.encode("utf-8")],
               "texto-isca em Base64": [t.encode("ascii") for t in _variantes_base64(isca.encode("utf-8"))],
               "chave privada": [b"PRIVATE" b" KEY"]}
    lidos, achados, viu_alvo = 0, [], False
    for base, _dirs, nomes in os.walk(DIR_SIMULACAO):
        for nome in nomes:
            caminho = os.path.join(base, nome)
            try:
                with open(caminho, "rb") as f:
                    dados = f.read()
            except OSError:
                continue
            lidos += 1
            viu_alvo = viu_alvo or os.path.samefile(caminho, alvo)
            for rotulo, padroes in agulhas.items():
                if any(p in dados for p in padroes):
                    achados.append(f"{rotulo} em {os.path.relpath(caminho, DIR_SIMULACAO)}")
    if not viu_alvo:
        return falhou("o envelope da fixture não foi encontrado no volume; a leitura não prova nada")
    if achados:
        return falhou("Eva achou no volume do servidor: " + "; ".join(achados))
    return bloqueado(f"Eva leu os {lidos} arquivos do servidor (envelope Alice→Bruno incluído) e não achou o "
                     f"texto-isca em UTF-8 nem em Base64, nem chave privada: o servidor só guarda dados "
                     f"públicos e o texto cifrado (AES-256-GCM com chave que só Bruno deriva)")


# --- cenário 5: adulterar ----------------------------------------------------------------

def _inverter_bit_cifrado(env: dict) -> None:
    """Inverte 1 bit de 1 byte do `cifrado` DECODIFICADO e recodifica em Base64 válido."""
    bruto = bytearray(cripto.b64d(env["cifrado"]))
    bruto[len(bruto) // 2] ^= 0x01
    env["cifrado"] = cripto.b64e(bytes(bruto))


def _trocar_sal(env: dict) -> None:
    """Troca o `sal` do cabeçalho por outro valor válido do mesmo tipo e tamanho (16 B em Base64)."""
    atual = env["cabecalho"]["sal"]
    novo = atual
    while novo == atual:
        novo = cripto.b64e(os.urandom(16))
    env["cabecalho"]["sal"] = novo


def _cenario_adulterar(limpeza: _Limpeza) -> Resultado:
    senha_bruno = _senha_vitima(VITIMA)
    codigos = {}
    for rotulo, alterar in (("1 bit do cifrado", _inverter_bit_cifrado), ("sal do cabeçalho", _trocar_sal)):
        aid = _fixture(limpeza, _isca())
        caminho = _caminho_item(VITIMA, aid)
        registro = _ler_item(caminho)
        alterar(registro["envelope"])                      # Eva altera o arquivo direto no volume
        _gravar_item(caminho, registro)
        (r,) = _receber_itens(limpeza, VITIMA, senha_bruno, [aid])
        codigos[rotulo] = _codigo(r)
    if all(c == "assinatura_invalida" for c in codigos.values()):
        return bloqueado("Bruno recusou as duas adulterações por assinatura inválida (1 bit do cifrado; sal do "
                         "cabeçalho trocado): a Ed25519 de Alice cobre cabeçalho ‖ nonce ‖ cifrado e é "
                         "verificada antes de decifrar")
    return falhou("resultado em Bruno: " + "; ".join(f"{k} → {v}" for k, v in codigos.items())
                  + " (esperado assinatura_invalida nos dois)")


# --- cenário 6: redirecionar --------------------------------------------------------------

def _cenario_redirecionar(limpeza: _Limpeza) -> Resultado:
    senha_eva = mensageiro._senha()
    # (a) envelope intacto movido para a caixa de Eva
    aid1 = _fixture(limpeza, _isca())
    origem = _caminho_item(VITIMA, aid1)
    destino = limpeza.criado(_caminho_item(ATACANTE, aid1))
    _gravar_item(destino, _ler_item(origem))
    os.remove(origem)
    (r1,) = _receber_itens(limpeza, ATACANTE, senha_eva, [aid1])
    # (b) Eva também troca `para` por `eva` no cabeçalho
    aid2 = _fixture(limpeza, _isca())
    origem = _caminho_item(VITIMA, aid2)
    registro = _ler_item(origem)
    registro["envelope"]["cabecalho"]["para"] = ATACANTE
    destino = limpeza.criado(_caminho_item(ATACANTE, aid2))
    _gravar_item(destino, registro)
    os.remove(origem)
    (r2,) = _receber_itens(limpeza, ATACANTE, senha_eva, [aid2])
    c1, c2 = _codigo(r1), _codigo(r2)
    if c1 == "destinatario_nao_confere" and c2 == "assinatura_invalida":
        return bloqueado("destinatário não confere (envelope intacto na caixa de eva: verificação 1); com "
                         "para=eva no cabeçalho, o cliente de Eva recusa por assinatura inválida (verificação 3): "
                         "a assinatura Ed25519 e o AAD do AES-GCM cobrem o cabeçalho, e o info da HKDF "
                         "(mensageiro-v1|alice|bruno) prende a chave ao par remetente/destinatário")
    return falhou(f"envelope intacto → {c1} (esperado destinatario_nao_confere); "
                  f"para=eva → {c2} (esperado assinatura_invalida)")


# --- cenário 7: repetir ------------------------------------------------------------------

def _cenario_repetir(limpeza: _Limpeza) -> Resultado:
    senha_bruno = _senha_vitima(VITIMA)
    aid = _fixture(limpeza, _isca())
    copia = _ler_item(_caminho_item(VITIMA, aid))          # Eva copia o envelope do volume
    (r1,) = _receber_itens(limpeza, VITIMA, senha_bruno, [aid])
    if _codigo(r1) != "aceita":
        return falhou(f"a mensagem legítima não foi aceita por Bruno ({_codigo(r1)}); a repetição não foi testada")
    _gravar_item(limpeza.criado(_caminho_item(VITIMA, aid)), copia)  # Eva recoloca a cópia
    (r2,) = _receber_itens(limpeza, VITIMA, senha_bruno, [aid])
    if _codigo(r2) == "mensagem_repetida":
        return bloqueado("Bruno aceitou a original e recusou a cópia recolocada por Eva como repetida: o id "
                         "do cabeçalho (assinado) já estava no estado cifrado de Bruno")
    return falhou(f"a cópia recolocada deu {_codigo(r2)} (esperado mensagem_repetida)")


# --- cenário 8: falsificar ---------------------------------------------------------------

def _cenario_falsificar(limpeza: _Limpeza) -> Resultado:
    senha_bruno = _senha_vitima(VITIMA)
    _senha, _pasta, chaves_eva, sessao_eva = _sessao_atacante()
    try:
        pacote_bruno = sessao_eva.obter_pacote(VITIMA)
    except rede.ErroRede as e:
        raise FixtureFalhou(f"pacote de {VITIMA} indisponível ({e.codigo})") from None
    # envelope de=alice assinado com a Ed25519 de Eva
    env = cripto.montar_envelope(REMETENTE, VITIMA, _isca(), chaves_eva, pacote_bruno, _agora())
    try:
        r = sessao_eva.enviar_envelope(env)
    except rede.ErroRede as e:
        if not (e.status == 403 and e.codigo == "remetente_diferente_do_cn"):
            return falhou(f"POST recusado com {e.status} {e.codigo} (esperado 403 remetente_diferente_do_cn)")
    else:
        limpeza.criado(_caminho_item(VITIMA, r.get("armazenamento_id", "")))
        return falhou(f"o servidor aceitou envelope de={REMETENTE} vindo do certificado de {ATACANTE}")
    # 2ª camada: Eva coloca o envelope direto no volume
    aid = secrets.token_hex(16)
    _gravar_item(limpeza.criado(_caminho_item(VITIMA, aid)),
                 {"recebido_em": _agora().strftime("%Y-%m-%dT%H:%M:%SZ"), "envelope": env})
    (r2,) = _receber_itens(limpeza, VITIMA, senha_bruno, [aid])
    if _codigo(r2) == "assinatura_invalida":
        return bloqueado("o servidor recusou o POST (403 remetente_diferente_do_cn) e, colocado direto no "
                         "volume, Bruno recusou por assinatura inválida: a Ed25519 é de Eva, não a do pacote "
                         "de alice")
    return falhou(f"envelope falsificado no volume deu {_codigo(r2)} em Bruno (esperado assinatura_invalida)")


# --- cenário 9: trocar a chave ------------------------------------------------------------

def _cenario_trocar_chave(limpeza: _Limpeza) -> Resultado:
    _fixture(limpeza, _isca())                             # Alice fixa as chaves de Bruno (TOFU)
    alvo = os.path.join(DIR_SIMULACAO, "pacotes", f"{VITIMA}.json")
    pacote_eva = os.path.join(DIR_SIMULACAO, "pacotes", f"{ATACANTE}.json")
    try:
        original = mensageiro._ler(alvo)
        falso = mensageiro._ler(pacote_eva)
    except OSError:
        raise FixtureFalhou(f"pacotes de {VITIMA} e {ATACANTE} precisam estar publicados") from None
    senha = _senha_vitima(REMETENTE)
    try:
        mensageiro._gravar(alvo, falso, 0o644)             # Eva troca pacotes/bruno pelo pacote dela
        pasta, chaves, sessao = mensageiro._sessao(REMETENTE, senha)
        estado = mensageiro.carregar_estado(pasta, REMETENTE, senha)
        raiz = mensageiro._ler(os.path.join(pasta, "confianca", "raiz.pem"))
        inter = mensageiro._ler(os.path.join(pasta, "confianca", "intermediaria.pem"))
        try:
            r = mensageiro.enviar_mensagem(sessao, REMETENTE, VITIMA, _isca(), chaves, estado, raiz, inter, _agora())
        except mensageiro.ErroEnvio as e:
            causa = e.causa
        else:
            limpeza.criado(_caminho_item(VITIMA, r["resposta"]["armazenamento_id"]))
            causa = "enviado"
    finally:
        mensageiro._gravar(alvo, original, 0o644)          # restaura o pacote original de Bruno
    if mensageiro._ler(alvo) != original:
        return falhou(f"o pacote original de {VITIMA} NÃO foi restaurado")
    if causa == "chave_alterada":
        return bloqueado(f"o cliente de Alice alertou chave alterada e interrompeu o envio (sem "
                         f"--aceitar-chave-nova): a impressão SHA-256 fixada de {VITIMA} não confere; "
                         f"pacote original restaurado")
    return falhou(f"o envio de Alice terminou em '{causa}' (esperado alerta de chave alterada)")


def ataque_ler_servidor() -> Resultado:
    return _executar_mensagem(_cenario_ler_servidor)


def ataque_adulterar() -> Resultado:
    return _executar_mensagem(_cenario_adulterar)


def ataque_redirecionar() -> Resultado:
    return _executar_mensagem(_cenario_redirecionar)


def ataque_repetir() -> Resultado:
    return _executar_mensagem(_cenario_repetir)


def ataque_falsificar() -> Resultado:
    return _executar_mensagem(_cenario_falsificar)


def ataque_trocar_chave() -> Resultado:
    return _executar_mensagem(_cenario_trocar_chave)


# --- dispatcher ---------------------------------------------------------------------------

EXECUTORES = {
    "sem-certificado": ataque_sem_certificado,
    "ac-falsa": ataque_ac_falsa,
    "publicar-como-bruno": ataque_publicar_como_bruno,
    "ler-servidor": ataque_ler_servidor,
    "adulterar": ataque_adulterar,
    "redirecionar": ataque_redirecionar,
    "repetir": ataque_repetir,
    "falsificar": ataque_falsificar,
    "trocar-chave": ataque_trocar_chave,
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
    except (mensageiro.ErroCli, cripto.ErroAbertura) as e:
        # erro de uso (senha, certificado ausente). Mostrado aqui: rodando `python mensageiro.py`, o
        # main é `__main__` e o ErroCli deste módulo é outra classe, que ele não reconheceria.
        print(f"erro: {e}", file=sys.stderr)
        return 1
    except Exception as e:  # sem traceback; nunca vira BLOQUEADO
        r = falhou(f"erro inesperado ao montar o ataque ({type(e).__name__})")
    print(linha(cenario, r))
    return 0 if r.bloqueado else 1
