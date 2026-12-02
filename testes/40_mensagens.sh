#!/usr/bin/env bash
# Grupo "Mensagens" (Etapa 5, T-015): envio de ponta a ponta, fixação de chaves (TOFU) e caixa do destinatário.
# Carregado por testar.sh depois de 30_registro.sh e 31_registro_cli.sh (usa _cli, _garantir_registro,
# _senha_reg e _py_registro de lá). Senhas: as SENHA_<ID> do arquivo de variáveis (nunca fixas, nunca impressas).
GRUPO_ARQUIVO="Mensagens"

# enviar_cli <de> <para> <texto> [opções...]: roda `mensageiro.py enviar` no cliente; stdout+stderr juntos.
_enviar_cli() {
    local de="$1" para="$2" texto="$3"; shift 3
    MENSAGEIRO_SENHA="$(_senha_reg "$de")" MSYS_NO_PATHCONV=1 \
        docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py enviar "$@" "$de" "$para" "$texto" 2>&1
}

# _caixa <usuario>: JSON canônico da caixa de entrada do usuário (GET /mensagens pela sessão dele).
_caixa() {
    _py_registro "$1" <<PY
import json, os, sys
sys.path.insert(0, "/app")
import cripto, rede
s = os.environ["E2E_SENHA"]
ch = cripto.abrir_arquivo_chaves("$1", s, open("/dados/$1/chaves.enc", "rb").read())
sess = rede.abrir_sessao("/dados/$1", ch["p256"], s)
print(json.dumps(sess.listar_mensagens(), sort_keys=True))
PY
}

# _n_caixa <usuario>: quantidade de envelopes na caixa.
_n_caixa() {
    _py_registro "$1" <<PY
import os, sys
sys.path.insert(0, "/app")
import cripto, rede
s = os.environ["E2E_SENHA"]
ch = cripto.abrir_arquivo_chaves("$1", s, open("/dados/$1/chaves.enc", "rb").read())
print(len(rede.abrir_sessao("/dados/$1", ch["p256"], s).listar_mensagens()))
PY
}

# _impressao_de <usuario>: SHA-256 de ed25519_pub||x25519_pub calculado das chaves privadas do próprio usuário.
_impressao_de() {
    _py_registro "$1" <<PY
import hashlib, os, sys
sys.path.insert(0, "/app")
import cripto
from cryptography.hazmat.primitives import serialization as s
ch = cripto.abrir_arquivo_chaves("$1", os.environ["E2E_SENHA"], open("/dados/$1/chaves.enc", "rb").read())
raw = lambda k: k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)
print(hashlib.sha256(raw(ch["ed25519"]) + raw(ch["x25519"])).hexdigest())
PY
}

# _fixada <de> <para>: impressão que o <de> guardou em estado.enc para o <para> (vazio se não houver).
_fixada() {
    _py_registro "$1" <<PY
import os, sys
sys.path.insert(0, "/app")
import cripto
try:
    est = cripto.abrir_estado("$1", os.environ["E2E_SENHA"], open("/dados/$1/estado.enc", "rb").read())
    print(est["fixados"].get("$2", ""))
except Exception:
    print("")
PY
}

AC_009_6_primeiro_contato_grava_o_sha256_das_chaves_do_destinatario() {
    _garantir_registro || return 1
    _cli rm -f /dados/alice/estado.enc
    local saida esperado fixada
    saida="$(_enviar_cli alice bruno "primeiro contato")" || { echo "$saida"; return 1; }
    printf '%s\n' "$saida" | grep -q "primeiro contato com bruno: chaves fixadas" || { echo "sem aviso de fixação: $saida"; return 1; }
    esperado="$(_impressao_de bruno)"
    fixada="$(_fixada alice bruno)"
    [ -n "$esperado" ] && [ "${#esperado}" -eq 64 ] || { echo "impressão de bruno não calculada"; return 1; }
    [ "$fixada" = "$esperado" ] || { echo "fixada=$fixada esperado=$esperado"; return 1; }
}

AC_009_7_chave_alterada_alerta_e_exige_confirmacao_explicita() {
    _garantir_registro || return 1
    local saida antes depois nova fixada
    _cli rm -f /dados/alice/estado.enc
    saida="$(_enviar_cli alice bruno "fixando")" || { echo "$saida"; return 1; }
    # Bruno troca as chaves: apaga a pasta e se registra de novo (novas chaves e novo certificado)
    _cli sh -c "rm -rf /dados/bruno/* /dados/bruno/.[!.]*" >/dev/null 2>&1
    saida="$(MENSAGEIRO_SENHA="$(_senha_reg bruno)" scripts/registrar_usuario.sh bruno 2>&1)" || { echo "$saida"; return 1; }
    antes="$(_n_caixa bruno)"
    # sem a opção: alerta, código != 0 e nada enviado
    if saida="$(_enviar_cli alice bruno "não deve sair")"; then echo "enviou apesar da chave alterada: $saida"; return 1; fi
    printf '%s\n' "$saida" | grep -q "ALERTA" || { echo "sem alerta: $saida"; return 1; }
    depois="$(_n_caixa bruno)"
    [ "$antes" = "$depois" ] || { echo "caixa mudou ($antes -> $depois): o envio não foi interrompido"; return 1; }
    # com a confirmação explícita: envia e atualiza a impressão fixada
    saida="$(_enviar_cli alice bruno "agora sim" --aceitar-chave-nova)" || { echo "$saida"; return 1; }
    nova="$(_impressao_de bruno)"; fixada="$(_fixada alice bruno)"
    [ "$fixada" = "$nova" ] || { echo "impressão não atualizada: $fixada != $nova"; return 1; }
    [ "$(_n_caixa bruno)" -eq $((antes + 1)) ] || { echo "a mensagem confirmada não chegou"; return 1; }
}

AC_010_7_envelope_no_servidor_nao_contem_o_texto() {
    _garantir_registro || return 1
    local texto saida id achados b64
    texto="texto-isca-$(date +%s)-$$-$RANDOM"
    saida="$(_enviar_cli alice bruno "$texto")" || { echo "$saida"; return 1; }
    id="$(printf '%s\n' "$saida" | sed -n 's/.*(id \([0-9a-f]\{32\}\)).*/\1/p')"
    [ -n "$id" ] || { echo "id não encontrado na saída: $saida"; return 1; }
    b64="$(printf '%s' "$texto" | _cli python -I -c 'import base64,sys; print(base64.b64encode(sys.stdin.buffer.read()).decode())')"
    # controle positivo: o envelope existe no volume do servidor (montado no cliente em /simulacao/servidor)
    _cli grep -rlF "$id" /simulacao/servidor | grep -q . || { echo "envelope $id não está no volume do servidor"; return 1; }
    achados="$(_cli grep -rlF -e "$texto" -e "$b64" /simulacao/servidor 2>/dev/null)"
    [ -z "$achados" ] || { echo "texto encontrado no servidor: $achados"; return 1; }
}

AC_010_9_remetente_do_cabecalho_diferente_do_certificado_e_recusado() {
    _garantir_registro || return 1
    local saida
    saida="$(_cli env "E2E_SENHA=$(_senha_reg eva)" "E2E_SENHA_ALICE=$(_senha_reg alice)" python -I - <<'PY' 2>&1
import datetime as dt, os, sys
sys.path.insert(0, "/app")
import cripto, rede
ler = lambda u, s: cripto.abrir_arquivo_chaves(u, s, open(f"/dados/{u}/chaves.enc", "rb").read())
alice = ler("alice", os.environ["E2E_SENHA_ALICE"])
eva = ler("eva", os.environ["E2E_SENHA"])
sess_eva = rede.abrir_sessao("/dados/eva", eva["p256"], os.environ["E2E_SENHA"])
pac_bruno = sess_eva.obter_pacote("bruno")
# envelope legítimo de alice->bruno, mas entregue pela sessão (certificado) da Eva
env = cripto.montar_envelope("alice", "bruno", "forjado pela eva", alice, pac_bruno, dt.datetime.now(dt.timezone.utc))
try:
    sess_eva.enviar_envelope(env)
    print("ACEITOU")
except rede.ErroRede as e:
    print(e.status, e.codigo)
PY
)"
    [ "${saida##*$'\n'}" = "403 remetente_diferente_do_cn" ] || { echo "$saida"; return 1; }
}

AC_010_10_envelope_aceito_fica_na_caixa_do_destinatario() {
    _garantir_registro || return 1
    local saida id caixa_bruno caixa_eva
    saida="$(_enviar_cli alice bruno "para a caixa do bruno")" || { echo "$saida"; return 1; }
    id="$(printf '%s\n' "$saida" | sed -n 's/.*(id \([0-9a-f]\{32\}\)).*/\1/p')"
    [ -n "$id" ] || { echo "id não encontrado: $saida"; return 1; }
    caixa_bruno="$(_caixa bruno)"; caixa_eva="$(_caixa eva)"
    printf '%s' "$caixa_bruno" | grep -q "\"id\": \"$id\"" || { echo "o envelope $id não está na caixa de bruno"; return 1; }
    printf '%s' "$caixa_bruno" | grep -q '"de": "alice"' || { echo "remetente não é alice"; return 1; }
    ! printf '%s' "$caixa_eva" | grep -q "\"id\": \"$id\"" || { echo "o envelope apareceu na caixa de eva"; return 1; }
}
