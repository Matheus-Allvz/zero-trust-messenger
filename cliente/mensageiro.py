"""CLI do Mensageiro Seguro (T-014: registrar, instalar-certificado, publicar, diretorio).

Pasta do usuário: <MENSAGEIRO_DADOS>/<id> (padrão /dados/<id>), com `chaves.enc`, `csr.pem`,
`certificado.pem`, `confianca/{raiz.pem,intermediaria.pem}` e `mensageiro.log`.
Senha: variável MENSAGEIRO_SENHA; se ausente, `getpass`. Nenhuma chave privada sai desta pasta.
"""
import argparse
import datetime as dt
import getpass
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
        quem = getattr(args, "id", None) or getattr(args, "como", None)
        if quem and cripto._ID_RE.fullmatch(quem):
            # só o tipo e a mensagem (limitada): as exceções daqui não carregam chave, senha nem texto de mensagem
            _log(os.path.join(DIR_DADOS, quem), f"{args.comando}: erro inesperado {type(e).__name__}: {str(e)[:200]}")
        print("erro: operação falhou (veja mensageiro.log)", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
