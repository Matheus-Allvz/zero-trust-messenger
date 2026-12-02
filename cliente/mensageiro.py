"""CLI do Mensageiro Seguro (registrar, instalar-certificado, publicar, diretorio, enviar, receber, historico, atacar).

Pasta do usuário: <MENSAGEIRO_DADOS>/<id> (padrão /dados/<id>), com `chaves.enc`, `csr.pem`,
`certificado.pem`, `confianca/{raiz.pem,intermediaria.pem}` e `mensageiro.log`.
Senha: variável MENSAGEIRO_SENHA; se ausente, `getpass`. Nenhuma chave privada sai desta pasta.
"""
import argparse
import datetime as dt
import getpass
import json
import os
import sys

from cryptography import x509
from cryptography.hazmat.primitives import serialization

import cripto
import pki
import rede

DIR_DADOS = os.environ.get("MENSAGEIRO_DADOS", "/dados")
DIR_PKI = os.environ.get("MENSAGEIRO_PKI", "/pki")  # volume público da PKI (somente leitura)
LIMITE_CERT = 16 * 1024


class ErroCli(Exception):
    """Erro para mostrar ao usuário (mensagem curta, sem detalhe técnico)."""


# --- apoio ----------------------------------------------------------------------------

def _pasta(id_usuario: str) -> str:
    if not cripto._ID_RE.fullmatch(id_usuario):
        raise ErroCli("identificador inválido (use letras minúsculas, números, '-' ou '_', 2 a 32 caracteres)")
    return os.path.join(DIR_DADOS, id_usuario)


def _agora() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _log(pasta: str, texto: str) -> None:
    """Log técnico: sem texto de mensagem nem chave."""
    try:
        os.makedirs(pasta, exist_ok=True)
        with open(os.path.join(pasta, "mensageiro.log"), "a", encoding="utf-8") as f:
            f.write(f"{_agora().strftime('%Y-%m-%dT%H:%M:%SZ')} {texto}\n")
    except OSError:
        pass


def _senha(confirmar: bool = False) -> str:
    senha = os.environ.get("MENSAGEIRO_SENHA")
    if senha is None:
        senha = getpass.getpass("Senha: ")
        if confirmar and getpass.getpass("Repita a senha: ") != senha:
            raise ErroCli("as senhas não conferem")
    if not senha:
        raise ErroCli("a senha não pode ser vazia")
    return senha


def _gravar(caminho: str, dados: bytes, modo: int = 0o600) -> None:
    """Escrita atômica (temporário + substituição) com modo restrito."""
    tmp = caminho + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, modo)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(dados)
        os.replace(tmp, caminho)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def _ler(caminho: str) -> bytes:
    with open(caminho, "rb") as f:
        return f.read()


def _abrir_chaves(id_usuario: str, pasta: str, senha: str) -> dict:
    try:
        blob = _ler(os.path.join(pasta, "chaves.enc"))
    except OSError:
        blob = None
    return cripto.abrir_arquivo_chaves(id_usuario, senha, blob)  # ErroAbertura: mensagem única


# --- comandos -------------------------------------------------------------------------

def cmd_registrar(args) -> int:
    id_usuario = args.id
    pasta = _pasta(id_usuario)
    if os.path.exists(os.path.join(pasta, "chaves.enc")):
        raise ErroCli(f"{id_usuario} já está registrado; as chaves existentes não foram alteradas")
    senha = _senha(confirmar=True)
    os.makedirs(pasta, exist_ok=True)
    chaves = cripto.gerar_chaves()  # P-256 (mTLS), Ed25519 (assinatura), X25519 (acordo)
    # CSR primeiro: se algo cair entre os dois arquivos, ainda não há chaves.enc e o registro pode ser refeito.
    _gravar(os.path.join(pasta, "csr.pem"), pki.criar_csr(chaves["p256"], id_usuario), 0o644)
    _gravar(os.path.join(pasta, "chaves.enc"), cripto.cifrar_arquivo_chaves(id_usuario, senha, chaves))
    _log(pasta, f"registrar {id_usuario}: chaves.enc e csr.pem criados")
    print(f"registrado: {id_usuario}")
    print(f"  chaves (cifradas): {os.path.join(pasta, 'chaves.enc')}")
    print(f"  CSR (só o DN, sem chave privada): {os.path.join(pasta, 'csr.pem')}")
    return 0


def cmd_instalar_certificado(args) -> int:
    id_usuario = args.id
    pasta = _pasta(id_usuario)
    try:
        csr = x509.load_pem_x509_csr(_ler(os.path.join(pasta, "csr.pem")))
    except (OSError, ValueError):
        raise ErroCli(f"{id_usuario} não tem CSR: rode primeiro 'registrar {id_usuario}'")
    dados = sys.stdin.buffer.read(LIMITE_CERT + 1)
    if len(dados) > LIMITE_CERT:
        raise ErroCli("certificado grande demais")
    try:
        cert = x509.load_pem_x509_certificate(dados)
    except ValueError:
        raise ErroCli("o texto recebido não é um certificado PEM válido")
    # a chave pública do certificado tem de ser a do CSR local (a privada nunca saiu daqui)
    pub = serialization.PublicFormat.SubjectPublicKeyInfo
    if cert.public_key().public_bytes(serialization.Encoding.DER, pub) != \
            csr.public_key().public_bytes(serialization.Encoding.DER, pub):
        raise ErroCli("o certificado não corresponde ao CSR deste usuário")
    raiz, inter = os.path.join(DIR_PKI, "raiz.pem"), os.path.join(DIR_PKI, "intermediaria.pem")
    try:
        raiz_pem, inter_pem = _ler(raiz), _ler(inter)
    except OSError:
        raise ErroCli("raiz e intermediária não encontradas no volume da PKI")
    try:
        pki.validar_cadeia(dados, raiz_pem, inter_pem, _agora(), id_usuario)
    except pki.ErroPki as e:
        _log(pasta, f"instalar-certificado {id_usuario}: recusado ({e.causa})")
        raise ErroCli(f"certificado recusado: {e.detalhe}")
    os.makedirs(os.path.join(pasta, "confianca"), exist_ok=True)
    _gravar(os.path.join(pasta, "confianca", "raiz.pem"), raiz_pem, 0o644)
    _gravar(os.path.join(pasta, "confianca", "intermediaria.pem"), inter_pem, 0o644)
    _gravar(os.path.join(pasta, "certificado.pem"), dados, 0o644)
    _log(pasta, f"instalar-certificado {id_usuario}: certificado serial {cert.serial_number:X} instalado")
    print(f"certificado instalado: {id_usuario} (serial {cert.serial_number:X}, "
          f"válido até {cert.not_valid_after_utc.strftime('%Y-%m-%d')})")
    return 0


def _sessao(id_usuario: str, senha: str):
    pasta = _pasta(id_usuario)
    chaves = _abrir_chaves(id_usuario, pasta, senha)
    if not os.path.exists(os.path.join(pasta, "certificado.pem")):
        raise ErroCli(f"{id_usuario} ainda não tem certificado instalado")
    return pasta, chaves, rede.abrir_sessao(pasta, chaves["p256"], senha)


def cmd_publicar(args) -> int:
    id_usuario = args.id
    senha = _senha()
    pasta, chaves, sessao = _sessao(id_usuario, senha)
    cert_pem = _ler(os.path.join(pasta, "certificado.pem"))
    pacote = cripto.montar_pacote(id_usuario, chaves, cert_pem, _agora())
    try:
        sessao.publicar_pacote(id_usuario, pacote)
    except rede.ErroRede as e:
        _log(pasta, f"publicar {id_usuario}: recusado ({e.status} {e.codigo})")
        raise ErroCli(f"o servidor recusou a publicação: {e.codigo}" if e.status else str(e.detalhe))
    _log(pasta, f"publicar {id_usuario}: pacote publicado")
    print(f"pacote publicado: {id_usuario}")
    return 0


def _usuario_do_diretorio(como):
    if como:
        return como
    try:
        candidatos = sorted(n for n in os.listdir(DIR_DADOS)
                            if os.path.exists(os.path.join(DIR_DADOS, n, "certificado.pem")))
    except OSError:
        candidatos = []
    if len(candidatos) == 1:
        return candidatos[0]
    raise ErroCli("indique quem consulta: diretorio --como <id>")


def cmd_diretorio(args) -> int:
    id_usuario = _usuario_do_diretorio(args.como)
    senha = _senha()
    pasta, _, sessao = _sessao(id_usuario, senha)
    try:
        usuarios = sessao.diretorio()
    except rede.ErroRede as e:
        raise ErroCli(f"o servidor recusou a consulta: {e.codigo}" if e.status else str(e.detalhe))
    if not usuarios:
        print("(nenhum usuário publicado)")
    for u in usuarios:
        print(u)
    return 0


# --- envio (TDD §7.1) -----------------------------------------------------------------

ESTADO_INICIAL = {"ids_recebidos": [], "fixados": {}, "historico": []}


class ErroEnvio(Exception):
    """Envio interrompido antes de cifrar: `causa` é um código curto, a mensagem vai ao usuário."""

    def __init__(self, causa: str, mensagem: str):
        super().__init__(mensagem)
        self.causa = causa


def carregar_estado(pasta: str, id_usuario: str, senha: str) -> dict:
    """Estado local (`estado.enc`); sem arquivo, o estado inicial. Arquivo ilegível: ErroAbertura."""
    caminho = os.path.join(pasta, "estado.enc")
    if not os.path.exists(caminho):
        return {k: (v.copy() if hasattr(v, "copy") else v) for k, v in ESTADO_INICIAL.items()}
    estado = cripto.abrir_estado(id_usuario, senha, _ler(caminho))
    for k, v in ESTADO_INICIAL.items():
        estado.setdefault(k, v.copy())
    return estado


def salvar_estado(pasta: str, id_usuario: str, senha: str, estado: dict) -> None:
    _gravar(os.path.join(pasta, "estado.enc"), cripto.cifrar_estado(id_usuario, senha, estado))


def enviar_mensagem(sessao, de: str, para: str, texto: str, chaves: dict, estado: dict,
                    raiz_pem, inter_pem, agora, aceitar_chave_nova: bool = False, ao_fixar=None) -> dict:
    """Fluxo de envio do TDD §7.1. Qualquer falha antes de cifrar levanta e NADA é enviado.

    0. forma do pacote do destinatário; LCR baixada e validada (vencida ou ilegível interrompe)
    1. fixação (TOFU) ANTES da cadeia: chave diferente da fixada interrompe, salvo `aceitar_chave_nova`
    2. cadeia, validade, LCR, EKU, CN = id; 3. assinaturas Ed25519 e P-256 e vínculo
    4. só então fixa a impressão (primeira vez, ou troca confirmada): `ao_fixar(estado)` persiste
    5. cifra e assina; 6. POST. Devolve a resposta do servidor (`id`, `armazenamento_id`).
    """
    # texto: validado antes de qualquer rede (mensagem curta, sem repetir o texto)
    try:
        if len(texto.encode("utf-8")) > cripto.MAX_TEXTO:
            raise ErroEnvio("texto_grande", "o texto passa de 8 KiB")
    except UnicodeEncodeError:
        raise ErroEnvio("texto_invalido", "o texto não é UTF-8 válido") from None
    pacote = sessao.obter_pacote(para)
    try:
        cripto.validar_forma_pacote(pacote)
        lcrs = pki.validar_lcr(sessao.lcr(), raiz_pem, inter_pem, agora)
    except pki.ErroPki as e:
        raise ErroEnvio(e.causa, f"envio interrompido: {e.detalhe}") from None

    impressao = cripto.impressao(pacote)
    fixada = estado["fixados"].get(para)
    troca = fixada is not None and fixada != impressao
    if troca and not aceitar_chave_nova:
        raise ErroEnvio(
            "chave_alterada",
            f"ALERTA: as chaves públicas de {para} mudaram desde o primeiro contato "
            f"(fixada {fixada[:16]}…, atual {impressao[:16]}…). Envio interrompido. "
            f"Se a troca é legítima, confirme explicitamente com --aceitar-chave-nova.")

    try:
        cripto.validar_pacote(pacote, para, raiz_pem, inter_pem, lcrs, agora)
    except pki.ErroPki as e:
        raise ErroEnvio(e.causa, f"pacote de {para} recusado ({e.causa}): {e.detalhe}") from None

    if fixada != impressao:
        estado["fixados"][para] = impressao
        if ao_fixar:
            ao_fixar(estado)

    envelope = cripto.montar_envelope(de, para, texto, chaves, pacote, agora)
    resposta = sessao.enviar_envelope(envelope)
    return {"resposta": resposta, "impressao": impressao, "primeiro_contato": fixada is None, "troca": troca}


def cmd_enviar(args) -> int:
    de, para = args.de, args.para
    _pasta(para)  # só valida o formato do destinatário
    senha = _senha()
    pasta, chaves, sessao = _sessao(de, senha)
    estado = carregar_estado(pasta, de, senha)
    raiz = _ler(os.path.join(pasta, "confianca", "raiz.pem"))
    inter = _ler(os.path.join(pasta, "confianca", "intermediaria.pem"))
    try:
        r = enviar_mensagem(sessao, de, para, args.texto, chaves, estado, raiz, inter, _agora(),
                            args.aceitar_chave_nova, lambda e: salvar_estado(pasta, de, senha, e))
    except ErroEnvio as e:
        _log(pasta, f"enviar {de}->{para}: interrompido ({e.causa})")
        raise ErroCli(str(e)) from None
    except rede.ErroRede as e:
        _log(pasta, f"enviar {de}->{para}: servidor ({e.status} {e.codigo})")
        raise ErroCli(f"o servidor recusou: {e.codigo}" if e.status else str(e.detalhe)) from None
    if r["primeiro_contato"]:
        print(f"primeiro contato com {para}: chaves fixadas (SHA-256 {r['impressao']})")
    elif r["troca"]:
        print(f"aviso: nova chave de {para} aceita por --aceitar-chave-nova (SHA-256 {r['impressao']})")
    _log(pasta, f"enviar {de}->{para}: enviado id {r['resposta'].get('id')}")
    print(f"mensagem enviada: {de} -> {para} (id {r['resposta'].get('id')})")
    return 0


# --- recebimento (TDD §7.2) -----------------------------------------------------------

def _tela(texto: str) -> str:
    """Texto vindo de outra pessoa: troca caracteres de controle (exceto \\n e \\t) para não mexer no terminal."""
    return "".join(c if c in "\n\t" or (c.isprintable()) else f"\\u{ord(c):04x}" for c in texto)


def _campo_log(v) -> str:
    """Valor não confiável para o log: uma linha só, ASCII, limitado."""
    return json.dumps(str(v), ensure_ascii=True)[:120]


def _resolvedor(sessao, raiz_pem, inter_pem, agora):
    """`resolver_pacote(de)`: busca o pacote do remetente e o valida (LCR, cadeia, validade, vínculo).

    A LCR é baixada e validada uma vez por execução; se ela for inválida, todo remetente cai em `lcr`.
    """
    cache = {}
    lcr = {}

    def lcrs():
        if "v" not in lcr:
            try:
                lcr["v"] = pki.validar_lcr(sessao.lcr(), raiz_pem, inter_pem, agora)
            except pki.ErroPki as e:
                lcr["v"] = e
        if isinstance(lcr["v"], pki.ErroPki):
            raise lcr["v"]
        return lcr["v"]

    def resolver(de):
        if de not in cache:
            try:
                pacote = sessao.obter_pacote(de)
            except rede.ErroRede as e:
                if e.status != 404:
                    raise
                cache[de] = pki.ErroPki("pacote_ausente", "remetente sem pacote publicado")
            else:
                try:
                    lista = lcrs()
                    cripto.validar_pacote(pacote, de, raiz_pem, inter_pem, lista, agora)
                    cache[de] = pacote
                except pki.ErroPki as e:
                    cache[de] = e
        if isinstance(cache[de], pki.ErroPki):
            raise cache[de]
        return cache[de]

    return resolver


def processar_caixa(itens, usuario, chaves, estado, resolver, agora):
    """Abre cada item de `GET /mensagens` (já em ordem). Devolve (resultados, armazenamento_ids).

    Cada resultado é ("ok", id, de, momento, texto) ou ("descartada", MensagemDescartada, id_ou_None, de_ou_None).
    Todo envelope processado (aceito ou descartado) entra em `armazenamento_ids` para ser apagado.
    """
    resultados, ids = [], []
    for item in itens:
        env = item.get("envelope") if isinstance(item, dict) else None
        aid = item.get("armazenamento_id") if isinstance(item, dict) else None
        if isinstance(aid, str):
            ids.append(aid)
        cab = env.get("cabecalho") if isinstance(env, dict) else None
        id_msg = cab.get("id") if isinstance(cab, dict) else None
        de = cab.get("de") if isinstance(cab, dict) else None
        try:
            texto = cripto.abrir_envelope(env, usuario, chaves, estado, resolver, agora)
        except cripto.MensagemDescartada as d:
            resultados.append(("descartada", d, id_msg, de))
        else:
            resultados.append(("ok", id_msg, de, cab["momento"], texto))
    return resultados, ids


def cmd_receber(args) -> int:
    usuario = args.usuario
    senha = _senha()
    pasta, chaves, sessao = _sessao(usuario, senha)
    estado = carregar_estado(pasta, usuario, senha)
    raiz = _ler(os.path.join(pasta, "confianca", "raiz.pem"))
    inter = _ler(os.path.join(pasta, "confianca", "intermediaria.pem"))
    agora = _agora()
    try:
        itens = sessao.listar_mensagens()
        resultados, ids = processar_caixa(itens, usuario, chaves, estado, _resolvedor(sessao, raiz, inter, agora),
                                          agora)
    except rede.ErroRede as e:
        _log(pasta, f"receber {usuario}: servidor ({e.status} {e.codigo})")
        raise ErroCli(f"o servidor recusou: {e.codigo}" if e.status else str(e.detalhe)) from None
    if not itens:
        print("nenhuma mensagem nova")
        return 0
    # estado primeiro, depois a limpeza do servidor: se algo cair no meio, o replay seria barrado pelo registro
    salvar_estado(pasta, usuario, senha, estado)
    aceitas = descartadas = 0
    for r in resultados:
        if r[0] == "ok":
            aceitas += 1
            _, id_msg, de, momento, texto = r
            quando = dt.datetime.fromtimestamp(momento, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
            print(f"[{quando}] {de}: {_tela(texto)}")
            _log(pasta, f"receber {usuario}: aceita id {id_msg} de {de}")
        else:
            descartadas += 1
            _, d, id_msg, de = r
            print(f"mensagem descartada: {d.motivo}")
            _log(pasta, f"receber {usuario}: descartada codigo={d.codigo} id={_campo_log(id_msg)} "
                        f"de={_campo_log(de)} detalhe={_campo_log(d.detalhe)}")
    falhas = 0
    for aid in ids:
        try:
            sessao.apagar_mensagem(aid)
        except rede.ErroRede as e:
            if e.status != 404:
                falhas += 1
                _log(pasta, f"receber {usuario}: não apagou {_campo_log(aid)} ({e.status} {e.codigo})")
    print(f"{aceitas} aceita(s), {descartadas} descartada(s)" + (f", {falhas} sem apagar no servidor" if falhas else ""))
    return 0


def cmd_historico(args) -> int:
    usuario = args.usuario
    senha = _senha()
    pasta = _pasta(usuario)
    estado = carregar_estado(pasta, usuario, senha)
    if not estado["historico"]:
        print("(histórico vazio)")
    for h in estado["historico"]:
        quando = dt.datetime.fromtimestamp(h["momento"], dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        print(f"[{quando}] {h['de']}: {_tela(h['texto'])}")
    return 0


# --- ataques (TDD §8) -----------------------------------------------------------------

def cmd_atacar(args) -> int:
    import ataques  # import tardio: ataques usa as funções de apoio deste módulo
    return ataques.executar(args.cenario)


# --- entrada --------------------------------------------------------------------------

def montar_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="mensageiro.py", description="Mensageiro Seguro (cliente)")
    sub = p.add_subparsers(dest="comando", required=True)
    for nome, ajuda, fn in (
        ("registrar", "gera as chaves (arquivo cifrado) e o CSR; não usa a rede", cmd_registrar),
        ("instalar-certificado", "lê o certificado PEM do stdin, confere e instala", cmd_instalar_certificado),
        ("publicar", "monta, assina e publica o pacote público", cmd_publicar),
    ):
        s = sub.add_parser(nome, help=ajuda)
        s.add_argument("id")
        s.set_defaults(fn=fn)
    s = sub.add_parser("diretorio", help="lista os usuários com pacote publicado")
    s.add_argument("--como", metavar="ID", help="usuário (e certificado) que faz a consulta")
    s.set_defaults(fn=cmd_diretorio)
    s = sub.add_parser("enviar", help="cifra de ponta a ponta e envia uma mensagem")
    s.add_argument("de")
    s.add_argument("para")
    s.add_argument("texto")
    s.add_argument("--aceitar-chave-nova", action="store_true",
                   help="confirma explicitamente a troca das chaves de um destinatário já fixado")
    s.set_defaults(fn=cmd_enviar)
    for nome, ajuda, fn in (("receber", "abre e verifica a caixa de entrada", cmd_receber),
                            ("historico", "mostra as mensagens guardadas (estado cifrado)", cmd_historico)):
        s = sub.add_parser(nome, help=ajuda)
        s.add_argument("usuario")
        s.set_defaults(fn=fn)
    s = sub.add_parser("atacar", help="simula um ataque como eva e mostra se foi BLOQUEADO")
    s.add_argument("cenario", help="nome do cenário (um nome desconhecido lista os 10 válidos)")
    s.set_defaults(fn=cmd_atacar)
    return p


def main(argv=None) -> int:
    args = montar_parser().parse_args(argv)
    try:
        return args.fn(args)
    except ErroCli as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    except cripto.ErroAbertura as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("interrompido", file=sys.stderr)
        return 130
    except Exception as e:  # sem traceback nem detalhe técnico para o usuário
        quem = getattr(args, "id", None) or getattr(args, "como", None) or getattr(args, "de", None) or getattr(args, "usuario", None)
        if quem and cripto._ID_RE.fullmatch(quem):
            # só o tipo e a mensagem (limitada): as exceções daqui não carregam chave, senha nem texto de mensagem
            _log(os.path.join(DIR_DADOS, quem), f"{args.comando}: erro inesperado {type(e).__name__}: {str(e)[:200]}")
        print("erro: operação falhou (veja mensageiro.log)", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
