#!/usr/bin/env bash
# Grupo "Registro" (Etapa 4, REQ-005/007): sessão mTLS do cliente e chaves protegidas.
# Carregado por testar.sh; cada função AC_* é um teste (código 0 = OK).
# Pré-condição: `docker compose up -d` e a PKI inicializada (scripts/inicializar_pki.sh); se o proxy não
# responder, o teste tenta inicializar. O teste usa um diretório de usuário temporário DENTRO do contêiner
# cliente (/tmp/e2e-sessao), com chaves cifradas (como no fluxo real), e o apaga no fim.
GRUPO_ARQUIVO="Registro"

_E2E_DIR=/tmp/e2e-sessao
_E2E_SENHA=""   # aleatória a cada teste (_e2e_prepara); nenhuma senha fixa no repositório (ADR-014)

_cli() { MSYS_NO_PATHCONV=1 docker compose exec -T -e "E2E_DIR=$_E2E_DIR" -e "E2E_SENHA=$_E2E_SENHA" cliente "$@"; }
_cli_py() { _cli python -I - ; }   # script Python lido do stdin

# Cria o usuário de teste "alice" no cliente: chaves.enc cifrado, CSR levado à AC, certificado instalado,
# confianca/ com a raiz e a intermediária. Imprime só erros.
_e2e_prepara() {
    _E2E_SENHA="$(openssl rand -hex 16)"
    [ -n "$_E2E_SENHA" ] || { echo "openssl rand não gerou a senha de teste"; return 1; }
    _cli rm -rf "$_E2E_DIR" >/dev/null 2>&1
    local csr
    csr="$(_cli env PYTHONPATH=/app python -I - <<'PY'
import os, sys
sys.path.insert(0, "/app")
import cripto, pki
d, senha = os.environ["E2E_DIR"], os.environ["E2E_SENHA"]
os.makedirs(d + "/confianca")
ch = cripto.gerar_chaves()
open(d + "/chaves.enc", "wb").write(cripto.cifrar_arquivo_chaves("alice", senha, ch))
sys.stdout.write(pki.criar_csr(ch["p256"], "alice").decode())
PY
)" || { echo "falha ao criar as chaves de teste"; return 1; }
    printf '%s\n' "$csr" | scripts/emitir_usuario.sh alice 2>/dev/null \
        | _cli sh -c 'cat > "$E2E_DIR/certificado.pem"' || { echo "falha ao emitir o certificado"; return 1; }
    _cli sh -c 'cp /pki/raiz.pem /pki/intermediaria.pem "$E2E_DIR/confianca/"' || { echo "falha ao copiar a confiança"; return 1; }
}
_e2e_limpa() { _cli rm -rf "$_E2E_DIR" >/dev/null 2>&1; }

_e2e_proxy_pronto() {
    docker compose exec -T cliente python -I -c "
import socket,sys
s=socket.create_connection(('mensageiro.lab',8443),3)" >/dev/null 2>&1 && return 0
    scripts/inicializar_pki.sh >/dev/null 2>&1
    sleep 4
}

AC_005_9_cliente_confia_so_na_raiz_e_apresenta_o_certificado_do_usuario() {
    _e2e_proxy_pronto
    _e2e_prepara || { _e2e_limpa; return 1; }
    local saida rc
    saida="$(_cli python -I - <<'PY' 2>&1
import os, sys, ssl
sys.path.insert(0, "/app")
import cripto, rede
d, senha = os.environ["E2E_DIR"], os.environ["E2E_SENHA"]
ch = cripto.abrir_arquivo_chaves("alice", senha, open(d + "/chaves.enc", "rb").read())
s = rede.abrir_sessao(d, ch["p256"], senha)
# 1) confiança só na raiz, TLS 1.3, certificado do usuário apresentado: o proxy aceita (mTLS) e o servidor vê o CN
assert s.saude() == {"status": "ok"}, "saude"
# 2) TLS 1.3 e a raiz do projeto como ÚNICA âncora, mesmo depois de conectar (sem CAs do sistema)
ctx = s._s.get_adapter("https://").poolmanager.connection_pool_kw["ssl_context"]
assert len(ctx.get_ca_certs()) == 1, len(ctx.get_ca_certs())
assert ctx.minimum_version == ssl.TLSVersion.TLSv1_3
# 3) sem o certificado do usuário o proxy recusa (HTTP 400, ADR-008) ou derruba a conexão
raiz = d + "/confianca/raiz.pem"
c2 = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c2.minimum_version = ssl.TLSVersion.TLSv1_3
c2.load_verify_locations(raiz)
try:
    rede.Sessao(c2, raiz).saude(); raise SystemExit("o proxy aceitou conexão sem certificado de cliente")
except rede.ErroRede as e:
    assert e.status in (None, 400), e
# 4) uma raiz qualquer (outra AC) não valida o servidor: a conexão não se estabelece
import datetime as dt
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
k = ec.generate_private_key(ec.SECP256R1())
nome = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "AC Falsa")])
agora = dt.datetime.now(dt.timezone.utc)
falsa = (x509.CertificateBuilder().subject_name(nome).issuer_name(nome).public_key(k.public_key())
         .serial_number(x509.random_serial_number()).not_valid_before(agora - dt.timedelta(days=1))
         .not_valid_after(agora + dt.timedelta(days=1))
         .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
         .sign(k, hashes.SHA256()))
arq_falsa = d + "/raiz-falsa.pem"
open(arq_falsa, "wb").write(falsa.public_bytes(serialization.Encoding.PEM))
c3 = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c3.minimum_version = ssl.TLSVersion.TLSv1_3
c3.load_verify_locations(arq_falsa)
try:
    rede.Sessao(c3, arq_falsa).saude(); raise SystemExit("aceitou servidor de AC desconhecida")
except rede.ErroRede as e:
    assert e.status is None, e
print("ok")
PY
)"; rc=$?
    _e2e_limpa
    [ $rc -eq 0 ] && [ "${saida##*$'\n'}" = "ok" ] || { echo "$saida"; return 1; }
}

AC_007_9_chave_p256_nunca_em_claro_no_disco_durante_a_sessao() {
    _e2e_proxy_pronto
    _e2e_prepara || { _e2e_limpa; return 1; }
    local saida rc
    saida="$(_cli python -I - <<'PY' 2>&1
import os, sys, glob
sys.path.insert(0, "/app")
import cripto, rede
d, senha = os.environ["E2E_DIR"], os.environ["E2E_SENHA"]
ch = cripto.abrir_arquivo_chaves("alice", senha, open(d + "/chaves.enc", "rb").read())
# durante a exportação o arquivo da tmpfs existe, é cifrado e some em seguida
with rede.chave_cifrada_em_tmpfs(ch["p256"], senha) as arq:
    dados = open(arq, "rb").read()
    assert b"BEGIN ENCRYPTED PRIVATE KEY" in dados and b"BEGIN PRIVATE KEY" not in dados
assert not os.path.exists(arq), "arquivo da tmpfs não foi apagado"
# sessão completa: nada sobra na tmpfs e nenhum PEM de chave em claro no diretório do usuário
s = rede.abrir_sessao(d, ch["p256"], senha)
assert s.saude() == {"status": "ok"}
assert glob.glob("/dev/shm/*") == [], glob.glob("/dev/shm/*")
for raiz in (d, "/dev/shm"):
    for dirpath, _, nomes in os.walk(raiz):
        for n in nomes:
            conteudo = open(os.path.join(dirpath, n), "rb").read()
            assert b"BEGIN PRIVATE KEY" not in conteudo and b"BEGIN EC PRIVATE KEY" not in conteudo, n
# o arquivo de chaves não tem trecho legível
bruto = open(d + "/chaves.enc", "rb").read()
assert b"PRIVATE" not in bruto and b"p256" not in bruto
print("ok")
PY
)"; rc=$?
    _e2e_limpa
    [ $rc -eq 0 ] && [ "${saida##*$'\n'}" = "ok" ] || { echo "$saida"; return 1; }
}
