import copy
import datetime as dt
import http.server
import os
import ssl
import sys
import threading

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import cripto  # noqa: E402
import pki  # noqa: E402
import rede  # noqa: E402
from cripto import b64d, b64e, canonizar, gerar_chaves, impressao, montar_pacote, validar_pacote  # noqa: E402
from pki import ErroPki  # noqa: E402
from test_pki import AGORA, PEM, Pki, _cert, _nome  # noqa: E402


@pytest.fixture(scope="module")
def icp():
    return Pki()


@pytest.fixture(scope="module")
def alice(icp):
    chaves = gerar_chaves()
    cert = icp.folha("alice", chaves["p256"])
    return chaves, cert.public_bytes(PEM).decode()


@pytest.fixture(scope="module")
def pacote(alice):
    chaves, cert_pem = alice
    return montar_pacote("alice", chaves, cert_pem, AGORA)


def _validar(icp, pac, id_="alice", revogados=(), agora=AGORA):
    lcrs = pki.validar_lcr(icp.crl_pem(revogados), icp.raiz_pem, icp.inter_pem, agora)
    return validar_pacote(pac, id_, icp.raiz_pem, icp.inter_pem, lcrs, agora)


def _causa(icp, pac, **kw):
    with pytest.raises(ErroPki) as e:
        _validar(icp, pac, **kw)
    return e.value.causa


def test_AC_008_1_campos_do_pacote(pacote, alice):
    chaves, cert_pem = alice
    assert set(pacote) == {"corpo", "assinatura_ed25519", "assinatura_p256"}
    c = pacote["corpo"]
    assert set(c) == {"tipo", "versao", "id", "ed25519_pub", "x25519_pub", "certificado_pem", "publicado_em"}
    assert (c["tipo"], c["versao"], c["id"]) == ("pacote-publico", 1, "alice")
    assert len(b64d(c["ed25519_pub"])) == 32 and len(b64d(c["x25519_pub"])) == 32
    assert c["certificado_pem"] == cert_pem
    assert c["publicado_em"] == "2026-12-01T12:00:00Z"
    raw = serialization.Encoding.Raw, serialization.PublicFormat.Raw
    assert b64d(c["ed25519_pub"]) == chaves["ed25519"].public_key().public_bytes(*raw)
    assert b64d(c["x25519_pub"]) == chaves["x25519"].public_key().public_bytes(*raw)


def test_AC_008_2_assinatura_ed25519_sobre_corpo_canonico(pacote):
    c = pacote["corpo"]
    ed25519.Ed25519PublicKey.from_public_bytes(b64d(c["ed25519_pub"])).verify(
        b64d(pacote["assinatura_ed25519"]), canonizar(c))
    assert len(b64d(pacote["assinatura_ed25519"])) == 64


def test_assinatura_p256_ecdsa_sha256_com_a_chave_do_certificado(pacote):
    cert = x509.load_pem_x509_certificate(pacote["corpo"]["certificado_pem"].encode())
    cert.public_key().verify(b64d(pacote["assinatura_p256"]), canonizar(pacote["corpo"]),
                             ec.ECDSA(hashes.SHA256()))


def test_AC_008_3_vinculo_ed25519_ao_certificado(icp, alice, pacote):
    assert _validar(icp, pacote)["id"] == "alice"
    # Troca a Ed25519 por outra e re-assina SÓ com a nova: a assinatura P-256 (do certificado) não cobre.
    outra = ed25519.Ed25519PrivateKey.generate()
    forjado = copy.deepcopy(pacote)
    forjado["corpo"]["ed25519_pub"] = b64e(outra.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw))
    forjado["assinatura_ed25519"] = b64e(outra.sign(canonizar(forjado["corpo"])))
    assert _causa(icp, forjado) == "assinatura_p256_invalida"
    # Certificado de outra pessoa dentro do pacote da Alice (CN diferente do corpo.id)
    bruno = icp.folha("bruno").public_bytes(PEM).decode()
    forjado = copy.deepcopy(pacote)
    forjado["corpo"]["certificado_pem"] = bruno
    assert _causa(icp, forjado) in ("cn_diferente_do_id", "assinatura_p256_invalida")


@pytest.mark.parametrize("campo,novo", [
    ("tipo", "outro"), ("versao", 2), ("id", "bruno"),
    ("ed25519_pub", None), ("x25519_pub", None),
    ("publicado_em", "2026-12-01T12:00:01Z"),
])
def test_adulteracao_de_qualquer_campo_do_corpo_e_rejeitada(icp, pacote, campo, novo):
    if novo is None:
        novo = b64e(os.urandom(32))
    adulterado = copy.deepcopy(pacote)
    adulterado["corpo"][campo] = novo
    with pytest.raises(ErroPki):
        _validar(icp, adulterado, id_=adulterado["corpo"]["id"])


def test_adulteracao_do_certificado_e_das_assinaturas_e_rejeitada(icp, pacote):
    c = copy.deepcopy(pacote)
    pem = c["corpo"]["certificado_pem"]
    meio = len(pem) // 2
    c["corpo"]["certificado_pem"] = pem[:meio] + ("B" if pem[meio] != "B" else "C") + pem[meio + 1:]
    with pytest.raises(ErroPki):
        _validar(icp, c)
    for campo in ("assinatura_ed25519", "assinatura_p256"):
        a = copy.deepcopy(pacote)
        bruto = bytearray(b64d(a[campo]))
        bruto[-1] ^= 1
        a[campo] = b64e(bytes(bruto))
        with pytest.raises(ErroPki):
            _validar(icp, a)


def test_pacote_com_campo_extra_ou_ausente_e_malformado(icp, pacote):
    extra = copy.deepcopy(pacote)
    extra["corpo"]["a_mais"] = "x"
    assert _causa(icp, extra) == "pacote_malformado"
    extra = copy.deepcopy(pacote)
    extra["x"] = "y"
    assert _causa(icp, extra) == "pacote_malformado"
    falta = copy.deepcopy(pacote)
    del falta["assinatura_p256"]
    assert _causa(icp, falta) == "pacote_malformado"
    assert _causa(icp, "texto") == "pacote_malformado"
    ruim = copy.deepcopy(pacote)
    ruim["corpo"]["versao"] = True
    assert _causa(icp, ruim) == "pacote_malformado"
    ruim = copy.deepcopy(pacote)
    ruim["corpo"]["ed25519_pub"] = b64e(b"curto")
    assert _causa(icp, ruim) == "pacote_malformado"


def test_id_esperado_diferente_e_cadeia_e_revogacao(icp, alice, pacote):
    assert _causa(icp, pacote, id_="bruno") == "id_diferente"
    chaves, _ = alice
    cert = x509.load_pem_x509_certificate(pacote["corpo"]["certificado_pem"].encode())
    assert _causa(icp, pacote, revogados=[cert.serial_number]) == "revogado"
    assert _causa(icp, pacote, agora=AGORA + dt.timedelta(days=400)) in ("expirado", "lcr_vencida")
    # certificado de outra AC
    outra = Pki()
    ch = gerar_chaves()
    pac = montar_pacote("alice", ch, outra.folha("alice", ch["p256"]).public_bytes(PEM).decode(), AGORA)
    assert _causa(icp, pac) == "emissor_invalido"


def test_montar_pacote_recusa_certificado_de_outra_chave(icp):
    ch = gerar_chaves()
    cert = icp.folha("alice", ec.generate_private_key(ec.SECP256R1())).public_bytes(PEM)
    with pytest.raises(ValueError):
        montar_pacote("alice", ch, cert, AGORA)


def test_impressao_e_sha256_de_ed25519_mais_x25519(pacote):
    import hashlib

    c = pacote["corpo"]
    esperado = hashlib.sha256(b64d(c["ed25519_pub"]) + b64d(c["x25519_pub"])).hexdigest()
    assert impressao(pacote) == esperado and len(esperado) == 64
    outro = copy.deepcopy(pacote)
    outro["corpo"]["x25519_pub"] = b64e(os.urandom(32))
    assert impressao(outro) != esperado


# --- rede.py ------------------------------------------------------------------------

def test_chave_p256_so_cifrada_na_tmpfs_e_apagada(tmp_path):
    chave = ec.generate_private_key(ec.SECP256R1())
    with rede.chave_cifrada_em_tmpfs(chave, "senha", str(tmp_path)) as caminho:
        dados = open(caminho, "rb").read()
        assert b"BEGIN ENCRYPTED PRIVATE KEY" in dados
        assert b"BEGIN PRIVATE KEY" not in dados and b"EC PRIVATE KEY" not in dados
        assert os.stat(caminho).st_mode & 0o077 == 0 or os.name == "nt"
        with pytest.raises(TypeError):
            serialization.load_pem_private_key(dados, None)
    assert list(tmp_path.iterdir()) == []
    with pytest.raises(RuntimeError):
        with rede.chave_cifrada_em_tmpfs(chave, "senha", str(tmp_path)):
            raise RuntimeError("falha no meio")
    assert list(tmp_path.iterdir()) == []


class _Servidor:
    """Servidor HTTPS local que EXIGE certificado de cliente assinado pela raiz de teste."""

    def __init__(self, icp, tmp, *, versao_max=None, cert_servidor=None, chave_servidor=None):
        k = chave_servidor or ec.generate_private_key(ec.SECP256R1())
        cert = cert_servidor or _cert(
            _nome("localhost"), k.public_key(), icp.inter.subject, icp.k_inter,
            eku=[ExtendedKeyUsageOID.SERVER_AUTH]).public_bytes(PEM)
        self.pem = str(tmp / "srv.pem")
        open(self.pem, "wb").write(cert + icp.inter_pem + k.private_bytes(
            PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(self.pem)
        raiz = str(tmp / "raiz-srv.pem")
        open(raiz, "wb").write(icp.raiz_pem)
        ctx.load_verify_locations(raiz)
        ctx.verify_mode = ssl.CERT_REQUIRED
        if versao_max:
            ctx.maximum_version = versao_max
        self.cn = []

        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                par = self.connection.getpeercert()
                outer.cn.append(dict(x[0] for x in par["subject"])["commonName"])
                corpo = b'{"status":"ok"}'
                self.send_response(200)
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

            def log_message(self, *a):
                pass

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.socket = ctx.wrap_socket(self.srv.socket, server_side=True)
        self.url = f"https://localhost:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def fechar(self):
        self.srv.shutdown()
        self.srv.server_close()


def _pasta_usuario(icp, tmp, chaves, cert_pem, raiz_pem=None):
    d = tmp / "alice"
    (d / "confianca").mkdir(parents=True)
    (d / "certificado.pem").write_bytes(cert_pem.encode())
    (d / "confianca" / "raiz.pem").write_bytes(raiz_pem or icp.raiz_pem)
    (d / "confianca" / "intermediaria.pem").write_bytes(icp.inter_pem)
    return str(d)


def test_AC_005_9_sessao_confia_so_na_raiz_e_apresenta_o_certificado(icp, alice, tmp_path):
    chaves, cert_pem = alice
    shm = tmp_path / "shm"
    shm.mkdir()
    srv = _Servidor(icp, tmp_path)
    try:
        sessao = rede.abrir_sessao(_pasta_usuario(icp, tmp_path, chaves, cert_pem), chaves["p256"],
                                   "senha", srv.url, str(shm))
        assert sessao.saude() == {"status": "ok"}
        assert srv.cn == ["alice"]            # o servidor viu o certificado do usuário
        # depois de conectar o contexto continua com a raiz como única âncora (sem CAs do sistema)
        ctx = sessao._s.get_adapter("https://").poolmanager.connection_pool_kw["ssl_context"]
        assert len(ctx.get_ca_certs()) == 1
        assert list(shm.iterdir()) == []      # nada sobrou na tmpfs
    finally:
        srv.fechar()


def test_sessao_so_tem_a_raiz_como_ancora_e_exige_tls13(icp, alice, tmp_path):
    chaves, cert_pem = alice
    raiz = tmp_path / "r.pem"
    raiz.write_bytes(icp.raiz_pem)
    cadeia = tmp_path / "c.pem"
    cadeia.write_bytes(cert_pem.encode() + icp.inter_pem)
    ctx = rede.criar_contexto_tls(str(raiz), str(cadeia), chaves["p256"], "senha", str(tmp_path))
    assert len(ctx.get_ca_certs()) == 1
    assert ctx.minimum_version == ssl.TLSVersion.TLSv1_3
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname is True


def test_sessao_recusa_servidor_de_outra_ac_e_tls12(icp, alice, tmp_path):
    chaves, cert_pem = alice
    pasta = _pasta_usuario(icp, tmp_path, chaves, cert_pem)
    # servidor com certificado de outra AC (mesmos nomes, outras chaves)
    outra = Pki()
    k = ec.generate_private_key(ec.SECP256R1())
    cert_outra = _cert(_nome("localhost"), k.public_key(), outra.inter.subject, outra.k_inter,
                       eku=[ExtendedKeyUsageOID.SERVER_AUTH]).public_bytes(PEM)
    srv = _Servidor(outra, tmp_path, cert_servidor=cert_outra, chave_servidor=k)
    try:
        sessao = rede.abrir_sessao(pasta, chaves["p256"], "senha", srv.url, str(tmp_path))
        with pytest.raises(rede.ErroRede) as e:
            sessao.saude()
        assert e.value.codigo == "conexao_falhou"
    finally:
        srv.fechar()
    # servidor que só fala TLS 1.2
    srv = _Servidor(icp, tmp_path, versao_max=ssl.TLSVersion.TLSv1_2)
    try:
        sessao = rede.abrir_sessao(pasta, chaves["p256"], "senha", srv.url, str(tmp_path))
        with pytest.raises(rede.ErroRede):
            sessao.saude()
    finally:
        srv.fechar()
