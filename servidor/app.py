"""Servidor do Mensageiro Seguro (TDD §4.5; ADR-002, ADR-003, ADR-016).

Guarda o diretório de pacotes públicos e as caixas de entrada. Não decifra,
não verifica assinatura e não guarda chave privada (AC-018.6): valida só a
estrutura dos JSON. Toda rota passa por três portões, nesta ordem:
  1. X-Proxy-Token igual ao segredo (tempo constante) -> 403 proxy_nao_autenticado
  2. X-Cliente-Verify == "SUCCESS"                    -> 403 cliente_nao_verificado
  3. X-Cliente-CN válido e igual ao CN de X-Cliente-DN -> 403 identidade_invalida
A identidade do chamador é o CN.
"""

import base64
import binascii
import hmac
import json
import os
import re
import secrets
import tempfile
import threading
import time

from flask import Flask, Response, g, request

DADOS = os.environ.get("DADOS_DIR", "/dados")
PKI = os.environ.get("PKI_DIR", "/pki")
DIR_PACOTES = os.path.join(DADOS, "pacotes")
DIR_CAIXAS = os.path.join(DADOS, "caixas")

LIMITE_PACOTE = 16 * 1024
LIMITE_ENVELOPE = 64 * 1024

RE_ID = re.compile(r"^[a-z][a-z0-9_-]{1,31}$")  # ADR-009
RE_HEX32 = re.compile(r"^[0-9a-f]{32}$")
RE_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

CAMPOS_PACOTE = {"corpo", "assinatura_ed25519", "assinatura_p256"}
CAMPOS_CORPO = {"tipo", "versao", "id", "ed25519_pub", "x25519_pub",
                "certificado_pem", "publicado_em"}
CAMPOS_ENVELOPE = {"cabecalho", "nonce", "cifrado", "assinatura"}
CAMPOS_CABECALHO = {"versao", "de", "para", "id", "momento", "efemera_pub", "sal"}

trava = threading.Lock()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = LIMITE_ENVELOPE


class ErroApi(Exception):
    def __init__(self, status, codigo, detalhe):
        super().__init__(codigo)
        self.status, self.codigo, self.detalhe = status, codigo, detalhe


def erro(status, codigo, detalhe):
    return json_resposta({"erro": codigo, "detalhe": detalhe}, status)


def json_resposta(obj, status=200):
    return Response(json.dumps(obj, ensure_ascii=True), status=status,
                    mimetype="application/json")


@app.errorhandler(ErroApi)
def _erro_api(e):
    return erro(e.status, e.codigo, e.detalhe)


@app.errorhandler(404)
def _nao_encontrado(_e):
    return erro(404, "nao_encontrado", "recurso inexistente")


@app.errorhandler(405)
def _metodo(_e):
    return erro(405, "metodo_nao_permitido", "método não aceito nesta rota")


@app.errorhandler(413)
def _grande(_e):
    return erro(413, "muito_grande", "corpo acima do limite")


@app.errorhandler(500)
def _interno(_e):
    return erro(500, "erro_interno", "erro interno do servidor")


# ---------------------------------------------------------------- portões

def cn_do_dn(dn):
    """CN de um DN no formato do nginx (RFC 2253: "CN=alice,O=...,C=BR").

    Devolve o valor se houver exatamente um CN sem escapes; senão None.
    """
    partes, atual, escape = [], "", False
    for c in dn:
        if escape:
            atual += "\\" + c
            escape = False
        elif c == "\\":
            escape = True
        elif c in ",+":
            partes.append(atual)
            atual = ""
        else:
            atual += c
    if escape:
        return None
    partes.append(atual)
    cns = []
    for p in partes:
        nome, sep, valor = p.partition("=")
        if sep and nome.strip().upper() == "CN":
            cns.append(valor.strip())
    if len(cns) != 1 or "\\" in cns[0]:
        return None
    return cns[0]


@app.before_request
def portoes():
    segredo = os.environ.get("PROXY_TOKEN", "")
    token = request.headers.get("X-Proxy-Token", "")
    # Segredo vazio nunca autentica; comparação em tempo constante (ADR-003).
    if not segredo or not hmac.compare_digest(token.encode("utf-8"),
                                              segredo.encode("utf-8")):
        return erro(403, "proxy_nao_autenticado",
                    "requisição sem o token do proxy")
    if request.headers.get("X-Cliente-Verify") != "SUCCESS":
        return erro(403, "cliente_nao_verificado",
                    "certificado do cliente não verificado pelo proxy")
    cn = request.headers.get("X-Cliente-CN", "")
    dn = request.headers.get("X-Cliente-DN", "")
    if not RE_ID.match(cn) or cn_do_dn(dn) != cn:
        return erro(403, "identidade_invalida",
                    "CN ausente, inválido ou diferente do DN")
    g.cn = cn
    return None


# ------------------------------------------------------------- validação

def _sem_repetidas(pares):
    obj = {}
    for k, v in pares:
        if k in obj:
            raise ValueError("chave repetida")
        obj[k] = v
    return obj


def _constante_invalida(_nome):
    raise ValueError("constante não permitida")


def ler_json(limite):
    dados = request.get_data(cache=False)
    if len(dados) > limite:
        raise ErroApi(413, "muito_grande", f"corpo acima de {limite} bytes")
    try:
        return json.loads(dados.decode("utf-8"),
                          object_pairs_hook=_sem_repetidas,
                          parse_constant=_constante_invalida)
    except (UnicodeDecodeError, ValueError):
        raise ErroApi(400, "json_invalido", "corpo não é JSON válido")


def _estrutura(cond, detalhe):
    if not cond:
        raise ErroApi(400, "estrutura_invalida", detalhe)


def _campos(obj, esperados, nome):
    _estrutura(isinstance(obj, dict) and set(obj) == esperados,
               f"{nome}: campos devem ser exatamente {sorted(esperados)}")


def _inteiro(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _b64(v, nome, tam=None, minimo=1, maximo=None):
    """Base64 padrão estrito (só codificação, sem criptografia)."""
    _estrutura(isinstance(v, str) and v.isascii(), f"{nome}: Base64 inválido")
    try:
        bruto = base64.b64decode(v, validate=True)
    except (binascii.Error, ValueError):
        raise ErroApi(400, "estrutura_invalida", f"{nome}: Base64 inválido")
    _estrutura(base64.b64encode(bruto).decode("ascii") == v,
               f"{nome}: Base64 não canônico")
    if tam is not None:
        _estrutura(len(bruto) == tam, f"{nome}: deve ter {tam} bytes")
    else:
        _estrutura(len(bruto) >= minimo and (maximo is None or len(bruto) <= maximo),
                   f"{nome}: tamanho fora do permitido")


def validar_pacote(p):
    _campos(p, CAMPOS_PACOTE, "pacote")
    c = p["corpo"]
    _campos(c, CAMPOS_CORPO, "corpo")
    _estrutura(c["tipo"] == "pacote-publico", "corpo.tipo inválido")
    _estrutura(_inteiro(c["versao"]) and c["versao"] == 1, "corpo.versao inválida")
    _estrutura(isinstance(c["id"], str) and RE_ID.match(c["id"]), "corpo.id inválido")
    _b64(c["ed25519_pub"], "corpo.ed25519_pub", tam=32)
    _b64(c["x25519_pub"], "corpo.x25519_pub", tam=32)
    _estrutura(isinstance(c["certificado_pem"], str)
               and c["certificado_pem"].startswith("-----BEGIN CERTIFICATE-----")
               and "-----END CERTIFICATE-----" in c["certificado_pem"],
               "corpo.certificado_pem inválido")
    _estrutura(isinstance(c["publicado_em"], str) and RE_DATA.match(c["publicado_em"]),
               "corpo.publicado_em inválido")
    _b64(p["assinatura_ed25519"], "assinatura_ed25519", tam=64)
    _b64(p["assinatura_p256"], "assinatura_p256", minimo=8, maximo=80)


def validar_envelope(e):
    _campos(e, CAMPOS_ENVELOPE, "envelope")
    c = e["cabecalho"]
    _campos(c, CAMPOS_CABECALHO, "cabecalho")
    _estrutura(_inteiro(c["versao"]) and c["versao"] == 1, "cabecalho.versao inválida")
    for k in ("de", "para"):
        _estrutura(isinstance(c[k], str) and RE_ID.match(c[k]), f"cabecalho.{k} inválido")
    _estrutura(isinstance(c["id"], str) and RE_HEX32.match(c["id"]),
               "cabecalho.id deve ser hex de 32 caracteres")
    _estrutura(_inteiro(c["momento"]) and c["momento"] >= 0, "cabecalho.momento inválido")
    _b64(c["efemera_pub"], "cabecalho.efemera_pub", tam=32)
    _b64(c["sal"], "cabecalho.sal", tam=16)
    _b64(e["nonce"], "nonce", tam=12)
    # texto ≤ 8 KiB + etiqueta GCM de 16 B
    _b64(e["cifrado"], "cifrado", minimo=16, maximo=8 * 1024 + 16)
    _b64(e["assinatura"], "assinatura", tam=64)


# ----------------------------------------------------------- persistência

def gravar_atomico(caminho, dados):
    pasta = os.path.dirname(caminho)
    os.makedirs(pasta, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=pasta, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(dados)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, caminho)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


def caminho_pacote(uid):
    return os.path.join(DIR_PACOTES, f"{uid}.json")


def pasta_caixa(uid):
    return os.path.join(DIR_CAIXAS, uid)


def ler_arquivo_json(caminho):
    try:
        with open(caminho, "rb") as f:
            return json.loads(f.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def itens_caixa(uid):
    """Arquivos da caixa (nome gerado pelo servidor), do mais antigo ao mais novo."""
    pasta = pasta_caixa(uid)
    try:
        nomes = os.listdir(pasta)
    except FileNotFoundError:
        return []
    itens = []
    for nome in nomes:
        base, ext = os.path.splitext(nome)
        if ext != ".json" or not RE_HEX32.match(base):
            continue
        caminho = os.path.join(pasta, nome)
        try:
            momento = os.stat(caminho).st_mtime_ns
        except FileNotFoundError:
            continue
        itens.append((momento, base, caminho))
    itens.sort()
    return [(base, caminho) for _m, base, caminho in itens]


def agora_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ------------------------------------------------------------------ rotas

@app.get("/saude")
def saude():
    return json_resposta({"status": "ok"})


@app.put("/pacotes/<uid>")
def publicar(uid):
    if not RE_ID.match(uid):
        raise ErroApi(400, "id_invalido", "identificador fora do padrão")
    if uid != g.cn:
        raise ErroApi(403, "id_diferente_do_cn",
                      "só o dono do certificado pode publicar este pacote")
    pacote = ler_json(LIMITE_PACOTE)
    validar_pacote(pacote)
    if pacote["corpo"]["id"] != uid:
        raise ErroApi(422, "id_do_corpo_diferente", "corpo.id difere do id da rota")
    dados = json.dumps(pacote, ensure_ascii=True, sort_keys=True).encode("ascii")
    with trava:
        gravar_atomico(caminho_pacote(uid), dados)
    return json_resposta({"id": uid})


@app.get("/pacotes")
def diretorio():
    try:
        nomes = os.listdir(DIR_PACOTES)
    except FileNotFoundError:
        nomes = []
    usuarios = sorted(n[:-5] for n in nomes
                      if n.endswith(".json") and RE_ID.match(n[:-5]))
    return json_resposta({"usuarios": usuarios})


@app.get("/pacotes/<uid>")
def obter_pacote(uid):
    if not RE_ID.match(uid):
        raise ErroApi(404, "nao_encontrado", "pacote inexistente")
    try:
        with open(caminho_pacote(uid), "rb") as f:
            dados = f.read()
    except FileNotFoundError:
        raise ErroApi(404, "nao_encontrado", "pacote inexistente")
    # Devolve o arquivo como está: quem valida o pacote é o cliente.
    return Response(dados, status=200, mimetype="application/json")


@app.post("/mensagens")
def enviar():
    envelope = ler_json(LIMITE_ENVELOPE)
    validar_envelope(envelope)
    cab = envelope["cabecalho"]
    if cab["de"] != g.cn:
        raise ErroApi(403, "remetente_diferente_do_cn",
                      "o remetente do cabeçalho difere do certificado")
    para = cab["para"]
    with trava:
        if not os.path.isfile(caminho_pacote(para)):
            raise ErroApi(422, "destinatario_desconhecido",
                          "destinatário sem pacote publicado")
        for _nome, caminho in itens_caixa(para):
            atual = ler_arquivo_json(caminho)
            try:
                if atual["envelope"]["cabecalho"]["id"] == cab["id"]:
                    raise ErroApi(409, "id_repetido", "id já presente na caixa")
            except (TypeError, KeyError):
                continue
        armazenamento_id = secrets.token_hex(16)
        registro = {"recebido_em": agora_iso(), "envelope": envelope}
        dados = json.dumps(registro, ensure_ascii=True, sort_keys=True).encode("ascii")
        gravar_atomico(os.path.join(pasta_caixa(para), f"{armazenamento_id}.json"), dados)
    return json_resposta({"id": cab["id"], "armazenamento_id": armazenamento_id}, 201)


@app.get("/mensagens")
def caixa():
    mensagens = []
    with trava:
        for nome, caminho in itens_caixa(g.cn):
            atual = ler_arquivo_json(caminho)
            # Arquivo ilegível ou adulterado no volume segue com envelope null,
            # para o cliente descartá-lo (malformado) e apagá-lo pelo armazenamento_id.
            env = atual.get("envelope") if isinstance(atual, dict) else None
            mensagens.append({"armazenamento_id": nome, "envelope": env})
    return json_resposta({"mensagens": mensagens})


@app.delete("/mensagens/<armazenamento_id>")
def apagar(armazenamento_id):
    if not RE_HEX32.match(armazenamento_id):
        raise ErroApi(404, "nao_encontrado", "mensagem inexistente")
    caminho = os.path.join(pasta_caixa(g.cn), f"{armazenamento_id}.json")
    with trava:
        try:
            os.unlink(caminho)
        except FileNotFoundError:
            raise ErroApi(404, "nao_encontrado", "mensagem inexistente")
    return Response(status=204)


@app.get("/lcr")
def lcr():
    try:
        with open(os.path.join(PKI, "crl.pem"), "rb") as f:
            dados = f.read()
    except OSError:
        raise ErroApi(503, "lcr_indisponivel", "LCR ainda não publicada")
    if b"-----BEGIN X509 CRL-----" not in dados:
        raise ErroApi(503, "lcr_indisponivel", "LCR ilegível")
    return Response(dados, status=200, mimetype="application/x-pem-file")
