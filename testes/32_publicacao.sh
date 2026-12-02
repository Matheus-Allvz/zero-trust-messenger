#!/usr/bin/env bash
# Grupo "Registro" (Etapa 4, REQ-008): publicação do pacote e diretório, de ponta a ponta pelo proxy.
# Carregado por testar.sh depois de 31_registro_cli.sh (usa _cli, _garantir_registro, _senha_reg, _py_registro).
GRUPO_ARQUIVO="Registro"

# _cli_senha <usuario> <comando...>: roda `mensageiro.py <comando>` no cliente com a senha do usuário.
_cli_senha() {
    local u="$1"; shift
    MENSAGEIRO_SENHA="$(_senha_reg "$u")" MSYS_NO_PATHCONV=1 \
        docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py "$@" 2>&1
}

AC_008_4_cn_igual_ao_id_do_pacote_publicacao_aceita() {
    _garantir_registro || return 1
    local saida id
    saida="$(_cli_senha alice publicar alice)" || { echo "alice não conseguiu publicar o próprio pacote: $saida"; return 1; }
    printf '%s\n' "$saida" | grep -q "pacote publicado: alice" || { echo "saída inesperada: $saida"; return 1; }
    # o servidor guardou o pacote de alice (corpo.id = alice), visto pela sessão de bruno
    id="$(_py_registro bruno <<'PY' 2>&1
import os, sys
sys.path.insert(0, "/app")
import cripto, rede
s = os.environ["E2E_SENHA"]
ch = cripto.abrir_arquivo_chaves("bruno", s, open("/dados/bruno/chaves.enc", "rb").read())
print(rede.abrir_sessao("/dados/bruno", ch["p256"], s).obter_pacote("alice")["corpo"]["id"])
PY
)"
    [ "${id##*$'\n'}" = "alice" ] || { echo "o pacote de alice não está no servidor: $id"; return 1; }
}

AC_008_5_cn_diferente_do_id_do_pacote_publicacao_recusada() {
    _garantir_registro || return 1
    local saida
    # Eva (certificado de eva) tenta publicar um pacote com id bruno.
    saida="$(_py_registro eva <<'PY' 2>&1
import json, os, sys
sys.path.insert(0, "/app")
import cripto, rede
s = os.environ["E2E_SENHA"]
ch = cripto.abrir_arquivo_chaves("eva", s, open("/dados/eva/chaves.enc", "rb").read())
sess = rede.abrir_sessao("/dados/eva", ch["p256"], s)
antes = json.dumps(sess.obter_pacote("bruno"), sort_keys=True)
try:
    sess.publicar_pacote("bruno", sess.obter_pacote("bruno"))   # pacote válido de bruno, enviado pela eva
    print("ACEITOU")
except rede.ErroRede as e:
    print(e.status, e.codigo)
depois = json.dumps(sess.obter_pacote("bruno"), sort_keys=True)
print("intacto" if antes == depois else "ALTERADO")
PY
)"
    printf '%s\n' "$saida" | grep -qx "403 id_diferente_do_cn" || { echo "esperava 403 id_diferente_do_cn: $saida"; return 1; }
    printf '%s\n' "$saida" | grep -qx "intacto" || { echo "o pacote de bruno foi alterado pela tentativa: $saida"; return 1; }
}

AC_008_6_diretorio_lista_alice_e_bruno_depois_do_registro() {
    _garantir_registro || return 1
    local saida
    saida="$(_cli_senha alice diretorio --como alice)" || { echo "diretorio falhou: $saida"; return 1; }
    printf '%s\n' "$saida" | grep -qx "alice" || { echo "alice não está no diretório: $saida"; return 1; }
    printf '%s\n' "$saida" | grep -qx "bruno" || { echo "bruno não está no diretório: $saida"; return 1; }
}
