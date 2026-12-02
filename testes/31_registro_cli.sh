#!/usr/bin/env bash
# Grupo "Registro" (Etapa 4, T-014): alice, bruno e eva registrados por scripts/registrar_usuario.sh.
# Carregado por testar.sh depois de 30_registro.sh (usa _cli e _e2e_proxy_pronto de lá).
# As senhas são as SENHA_ALICE, SENHA_BRUNO e SENHA_EVA geradas por scripts/gerar_env.sh (ADR-014):
# lidas do arquivo de variáveis só quando preciso, nunca impressas e nunca fixas no repositório.
# O registro roda uma vez por execução do testar.sh (marcador no contêiner com o PID do testador);
# as pastas dos usuários no volume são apagadas antes de registrar.
GRUPO_ARQUIVO="Registro"

_REG_USUARIOS="alice bruno eva"

# Senha do usuário <id> (SENHA_<ID> do arquivo de variáveis); vazia se não existir.
_senha_reg() {
    local nome="SENHA_$(printf '%s' "$1" | tr 'a-z' 'A-Z')"
    [ -f "$RAIZ/.env" ] || return 0
    grep -E "^${nome}=" "$RAIZ/.env" | tail -1 | cut -d= -f2- | tr -d '\r'
}

_garantir_registro() {
    local marca="/tmp/.registro-$$" u saida senha
    _e2e_proxy_pronto
    _cli test -f "$marca" && return 0
    for u in $_REG_USUARIOS; do
        senha="$(_senha_reg "$u")"
        [ -n "$senha" ] || { echo "SENHA_$(printf '%s' "$u" | tr 'a-z' 'A-Z') ausente: gere o arquivo de variáveis com scripts/gerar_env.sh"; return 1; }
        _cli sh -c "rm -rf /dados/$u/* /dados/$u/.[!.]*" >/dev/null 2>&1
        if ! saida="$(MENSAGEIRO_SENHA="$senha" scripts/registrar_usuario.sh "$u" 2>&1)"; then
            echo "registro de $u falhou:"; printf '%s\n' "$saida"; return 1
        fi
    done
    _cli touch "$marca"
}

# Executa um script Python (stdin) no cliente com a senha do usuário <id> em E2E_SENHA.
_py_registro() { _cli env "E2E_SENHA=$(_senha_reg "$1")" python -I -; }

AC_007_1_registrar_gera_p256_ed25519_e_x25519() {
    _garantir_registro || return 1
    local u saida
    for u in $_REG_USUARIOS; do
        saida="$(_py_registro "$u" <<PY 2>&1
import os, sys
sys.path.insert(0, "/app")
import cripto
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, x25519
ch = cripto.abrir_arquivo_chaves("$u", os.environ["E2E_SENHA"], open("/dados/$u/chaves.enc", "rb").read())
assert isinstance(ch["p256"], ec.EllipticCurvePrivateKey) and ch["p256"].curve.name == "secp256r1"
assert isinstance(ch["ed25519"], ed25519.Ed25519PrivateKey)
assert isinstance(ch["x25519"], x25519.X25519PrivateKey)
print("ok")
PY
)" && [ "${saida##*$'\n'}" = "ok" ] || { echo "$u: $saida"; return 1; }
    done
}

AC_007_2_tres_chaves_privadas_em_um_unico_arquivo() {
    _garantir_registro || return 1
    local u saida
    for u in $_REG_USUARIOS; do
        saida="$(_py_registro "$u" <<PY 2>&1
import os, sys
sys.path.insert(0, "/app")
import cripto
d = "/dados/$u"
ch = cripto.abrir_arquivo_chaves("$u", os.environ["E2E_SENHA"], open(d + "/chaves.enc", "rb").read())
assert set(ch) == {"p256", "ed25519", "x25519"}            # as três no mesmo arquivo
for dirpath, _, nomes in os.walk(d):                       # nenhum outro arquivo guarda chave privada
    for n in nomes:
        if n != "chaves.enc":
            assert b"PRIVATE KEY" not in open(os.path.join(dirpath, n), "rb").read(), n
print("ok")
PY
)" && [ "${saida##*$'\n'}" = "ok" ] || { echo "$u: $saida"; return 1; }
    done
}

AC_007_7_arquivo_de_chaves_sem_trecho_legivel() {
    _garantir_registro || return 1
    local u saida
    for u in $_REG_USUARIOS; do
        saida="$(_py_registro "$u" <<PY 2>&1
bruto = open("/dados/$u/chaves.enc", "rb").read()
for t in (b"PRIVATE", b"BEGIN", b"p256", b"ed25519", b"x25519", b"$u", b'{"', b"MII", b"MC4C"):
    assert t not in bruto, t
assert bruto[0] == 1 and len(bruto) > 1 + 16 + 12 + 16
print("ok")
PY
)" && [ "${saida##*$'\n'}" = "ok" ] || { echo "$u: $saida"; return 1; }
    done
}

AC_003_8_par_do_certificado_nasce_no_cliente_e_so_o_csr_vai_a_ac() {
    _garantir_registro || return 1
    local u saida
    for u in $_REG_USUARIOS; do
        saida="$(_py_registro "$u" <<PY 2>&1
import os, sys
sys.path.insert(0, "/app")
import cripto
from cryptography import x509
from cryptography.hazmat.primitives import serialization as s
d = "/dados/$u"
csr_pem = open(d + "/csr.pem", "rb").read()
assert b"PRIVATE" not in csr_pem                              # o que vai à AC é só o CSR
csr = x509.load_pem_x509_csr(csr_pem)
cert = x509.load_pem_x509_certificate(open(d + "/certificado.pem", "rb").read())
ch = cripto.abrir_arquivo_chaves("$u", os.environ["E2E_SENHA"], open(d + "/chaves.enc", "rb").read())
der = lambda k: k.public_bytes(s.Encoding.DER, s.PublicFormat.SubjectPublicKeyInfo)
# a P-256 do certificado é a gerada no cliente (a mesma do CSR e do arquivo de chaves)
assert der(cert.public_key()) == der(csr.public_key()) == der(ch["p256"].public_key())
print("ok")
PY
)" && [ "${saida##*$'\n'}" = "ok" ] || { echo "$u: $saida"; return 1; }
    done
    # a AC não guarda chave privada de usuário em claro (as dela são cifradas)
    if MSYS_NO_PATHCONV=1 docker compose exec -T ac sh -c 'grep -rlE "BEGIN (EC |RSA )?PRIVATE KEY" /ac/dados /pki 2>/dev/null' | grep -q .; then
        echo "a AC tem chave privada em claro"; return 1
    fi
}

AC_018_7_nenhuma_chave_privada_de_usuario_sai_do_cliente() {
    _garantir_registro || return 1
    local u needles serv nome achados
    for u in $_REG_USUARIOS; do
        # as três privadas em Base64 (PKCS#8 DER), entregues às buscas só por stdin
        needles="$(_py_registro "$u" <<PY
import os, sys
sys.path.insert(0, "/app")
import cripto
ch = cripto.abrir_arquivo_chaves("$u", os.environ["E2E_SENHA"], open("/dados/$u/chaves.enc", "rb").read())
for k in ("p256", "ed25519", "x25519"):
    print(cripto.b64e(cripto._der(ch[k])))
PY
)" || { echo "não abriu as chaves de $u"; return 1; }
        [ "$(printf '%s\n' "$needles" | wc -l)" -eq 3 ] || { echo "chaves de $u não lidas"; return 1; }
        for serv in "ac /ac /pki" "proxy /proxy /pki" "servidor /dados /pki"; do
            # shellcheck disable=SC2086
            set -- $serv; nome="$1"; shift
            achados="$(printf '%s\n' "$needles" | MSYS_NO_PATHCONV=1 docker compose exec -T "$nome" grep -rlF -f - "$@" 2>/dev/null)"
            [ -z "$achados" ] || { echo "chave de $u encontrada em $nome: $achados"; return 1; }
        done
    done
}
