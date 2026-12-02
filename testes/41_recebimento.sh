#!/usr/bin/env bash
# Grupo "Mensagens" (Etapas 6, T-016): recebimento, descarte com motivo, log e histórico cifrado.
# Carregado por testar.sh depois de 40_mensagens.sh (usa _enviar_cli, _n_caixa, _senha_reg, _cli,
# _garantir_registro). Senhas: SENHA_<ID> do arquivo de variáveis (nunca fixas nem impressas).
GRUPO_ARQUIVO="Mensagens"

# _receber_cli <usuario>: roda `mensageiro.py receber` no cliente; stdout+stderr juntos.
_receber_cli() {
    MENSAGEIRO_SENHA="$(_senha_reg "$1")" MSYS_NO_PATHCONV=1 \
        docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py receber "$1" 2>&1
}

# _esvazia <usuario>: processa e apaga o que estiver na caixa (para o teste começar do zero).
_esvazia() { _receber_cli "$1" >/dev/null 2>&1; }

# _texto_unico: texto-isca que não aparece em nenhum outro lugar.
_texto_unico() { printf 'isca-%s-%s-%s' "$(date +%s)" "$$" "$RANDOM"; }

# _adultera_caixa <usuario>: inverte 1 bit do texto cifrado (decodificado) do envelope na caixa do usuário,
# direto no volume do servidor (montado no cliente), mantendo o Base64 válido.
_adultera_caixa() {
    _cli python -I - "$1" <<'PY'
import base64, glob, json, sys
arqs = sorted(glob.glob(f"/simulacao/servidor/caixas/{sys.argv[1]}/*.json"))
assert len(arqs) == 1, f"esperava 1 envelope na caixa, achei {len(arqs)}"
reg = json.load(open(arqs[0]))
bruto = bytearray(base64.b64decode(reg["envelope"]["cifrado"]))
bruto[0] ^= 1
reg["envelope"]["cifrado"] = base64.b64encode(bytes(bruto)).decode()
json.dump(reg, open(arqs[0], "w"))
print("adulterado")
PY
}

# _reregistra <usuario>: apaga a pasta do usuário e registra de novo (chaves e certificado novos).
_reregistra() {
    _cli sh -c "rm -rf /dados/$1/* /dados/$1/.[!.]*" >/dev/null 2>&1
    MENSAGEIRO_SENHA="$(_senha_reg "$1")" scripts/registrar_usuario.sh "$1" 2>&1
}

AC_011_3_pacote_do_remetente_invalido_descarta_a_mensagem() {
    _garantir_registro || return 1
    local saida t
    # (a) chave fixada: Bruno fixa a Alice; Alice troca as chaves; a mensagem nova é descartada
    _esvazia bruno
    _enviar_cli alice bruno "$(_texto_unico)" >/dev/null || { echo "alice não enviou (1)"; return 1; }
    _receber_cli bruno | grep -q "1 aceita(s)" || { echo "bruno não aceitou a primeira"; return 1; }
    _reregistra alice >/dev/null || { echo "re-registro de alice falhou"; return 1; }
    t="$(_texto_unico)"
    _enviar_cli alice bruno "$t" >/dev/null || { echo "alice não enviou (2)"; return 1; }
    saida="$(_receber_cli bruno)"
    printf '%s\n' "$saida" | grep -q "mensagem descartada: pacote do remetente inválido (chave_alterada)" \
        || { echo "esperava chave_alterada: $saida"; return 1; }
    printf '%s\n' "$saida" | grep -qF "$t" && { echo "o texto apareceu"; return 1; }
    # (b) certificado revogado: Alice envia, a AC revoga o certificado dela, Bruno descarta
    _cli rm -f /dados/bruno/estado.enc      # recomeça a fixação de bruno (a alice agora tem outras chaves)
    _enviar_cli alice bruno "$(_texto_unico)" >/dev/null || { echo "alice não enviou (3)"; return 1; }
    scripts/revogar.sh --usuario alice >/dev/null 2>&1 || { echo "revogar.sh falhou"; return 1; }
    saida="$(_receber_cli bruno)"
    printf '%s\n' "$saida" | grep -q "mensagem descartada: pacote do remetente inválido (lcr)" \
        || { echo "esperava descarte por revogação (lcr): $saida"; return 1; }
    # restaura o ambiente: alice com certificado novo e fixação de bruno limpa
    _reregistra alice >/dev/null || { echo "re-registro final de alice falhou"; return 1; }
    _cli rm -f /dados/bruno/estado.enc
}

AC_011_9_mensagem_que_passa_nas_seis_verificacoes_aparece_para_bruno() {
    _garantir_registro || return 1
    local t saida
    _esvazia bruno
    t="$(_texto_unico)"
    _enviar_cli alice bruno "$t" >/dev/null || { echo "alice não enviou"; return 1; }
    saida="$(_receber_cli bruno)" || { echo "$saida"; return 1; }
    printf '%s\n' "$saida" | grep -qF "alice: $t" || { echo "Bruno não viu o texto: $saida"; return 1; }
    printf '%s\n' "$saida" | grep -q "1 aceita(s), 0 descartada(s)" || { echo "$saida"; return 1; }
    [ "$(_n_caixa bruno)" = "0" ] || { echo "a caixa não foi esvaziada no servidor"; return 1; }
}

AC_011_10_um_byte_alterado_no_envelope_e_recusado() {
    _garantir_registro || return 1
    local t saida
    _esvazia bruno
    t="$(_texto_unico)"
    _enviar_cli alice bruno "$t" >/dev/null || { echo "alice não enviou"; return 1; }
    _adultera_caixa bruno >/dev/null || { echo "não adulterou o envelope"; return 1; }
    saida="$(_receber_cli bruno)"
    printf '%s\n' "$saida" | grep -q "mensagem descartada: assinatura inválida" || { echo "esperava assinatura inválida: $saida"; return 1; }
    printf '%s\n' "$saida" | grep -qF "$t" && { echo "o texto apareceu apesar do byte alterado"; return 1; }
    printf '%s\n' "$saida" | grep -q "0 aceita(s), 1 descartada(s)" || { echo "$saida"; return 1; }
    [ "$(_n_caixa bruno)" = "0" ] || { echo "o envelope adulterado não foi apagado do servidor"; return 1; }
}

AC_011_11_eva_nao_decifra_mensagem_destinada_a_bruno() {
    _garantir_registro || return 1
    local t saida
    _esvazia bruno; _esvazia eva
    t="$(_texto_unico)"
    _enviar_cli alice bruno "$t" >/dev/null || { echo "alice não enviou"; return 1; }
    saida="$(_receber_cli eva)"
    printf '%s\n' "$saida" | grep -qF "$t" && { echo "Eva viu o texto"; return 1; }
    printf '%s\n' "$saida" | grep -q "nenhuma mensagem nova" || { echo "a caixa da Eva não está vazia: $saida"; return 1; }
    # Eva com acesso ao volume tenta decifrar o envelope de Bruno com a chave dela
    saida="$(_cli env "E2E_SENHA=$(_senha_reg eva)" python -I - <<'PY' 2>&1
import glob, json, os, sys
sys.path.insert(0, "/app")
import cripto
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
arqs = glob.glob("/simulacao/servidor/caixas/bruno/*.json")
assert len(arqs) == 1, arqs
env = json.load(open(arqs[0]))["envelope"]
eva = cripto.abrir_arquivo_chaves("eva", os.environ["E2E_SENHA"], open("/dados/eva/chaves.enc", "rb").read())
cab = env["cabecalho"]
seg = eva["x25519"].exchange(cripto.x25519.X25519PublicKey.from_public_bytes(cripto.b64d(cab["efemera_pub"])))
for para in ("bruno", "eva"):
    chave = cripto.derivar_chave_mensagem(seg, cripto.b64d(cab["sal"]), "alice", para)
    try:
        AESGCM(bytes(chave)).decrypt(cripto.b64d(env["nonce"]), cripto.b64d(env["cifrado"]), cripto.canonizar(cab))
        raise SystemExit("EVA DECIFROU")
    except InvalidTag:
        pass
try:
    cripto.abrir_envelope(env, "eva", eva, {"ids_recebidos": [], "fixados": {}, "historico": []}, lambda de: None, __import__("datetime").datetime.now(__import__("datetime").timezone.utc))
    raise SystemExit("EVA ABRIU")
except cripto.MensagemDescartada as d:
    assert d.codigo == "destinatario_nao_confere"
print("ok")
PY
)"
    [ "${saida##*$'\n'}" = "ok" ] || { echo "$saida"; return 1; }
    _esvazia bruno
}

AC_012_2_descarte_registra_o_detalhe_tecnico_em_log() {
    _garantir_registro || return 1
    local t log
    _esvazia bruno
    t="$(_texto_unico)"
    _enviar_cli alice bruno "$t" >/dev/null || { echo "alice não enviou"; return 1; }
    _adultera_caixa bruno >/dev/null || { echo "não adulterou"; return 1; }
    _receber_cli bruno >/dev/null
    log="$(_cli cat /dados/bruno/mensageiro.log)"
    printf '%s\n' "$log" | grep -q "receber bruno: descartada codigo=assinatura_invalida" || { echo "log sem o descarte: $log"; return 1; }
    printf '%s\n' "$log" | grep -q 'detalhe="Ed25519' || { echo "log sem o detalhe técnico"; return 1; }
    printf '%s\n' "$log" | grep -qF "$t" && { echo "o texto da mensagem foi parar no log"; return 1; }
    return 0
}

AC_012_4_mensagens_guardadas_so_em_arquivo_cifrado() {
    _garantir_registro || return 1
    local t saida achados
    _esvazia bruno
    t="$(_texto_unico)"
    _enviar_cli alice bruno "$t" >/dev/null || { echo "alice não enviou"; return 1; }
    _receber_cli bruno | grep -qF "$t" || { echo "bruno não recebeu"; return 1; }
    _cli test -s /dados/bruno/estado.enc || { echo "sem estado.enc"; return 1; }
    achados="$(_cli grep -rlF -e "$t" /dados/bruno 2>/dev/null)"
    [ -z "$achados" ] || { echo "texto em claro no disco: $achados"; return 1; }
    saida="$(MENSAGEIRO_SENHA="$(_senha_reg bruno)" MSYS_NO_PATHCONV=1 docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py historico bruno 2>&1)"
    printf '%s\n' "$saida" | grep -qF "alice: $t" || { echo "o histórico não mostra a mensagem: $saida"; return 1; }
}
