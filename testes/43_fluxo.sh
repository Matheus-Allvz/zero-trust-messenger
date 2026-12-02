#!/usr/bin/env bash
# Grupo "Fluxo completo" (REQ-015 e REQ-018): registra Alice, Bruno e Eva do zero, troca mensagens nos dois
# sentidos e confere que o servidor só guarda dados públicos ou cifrados.
# Carregado por testar.sh depois de 42_validacao_destinatario.sh (usa _cli, _senha_reg, _enviar_cli,
# _receber_cli, _esvazia, _texto_unico, _garantir_registro, _REG_USUARIOS).
GRUPO_ARQUIVO="Fluxo completo"

AC_015_2_registra_alice_bruno_e_eva_do_zero() {
    local u saida senha diretorio
    _e2e_proxy_pronto
    for u in $_REG_USUARIOS; do
        senha="$(_senha_reg "$u")"
        [ -n "$senha" ] || { echo "SENHA_$(printf '%s' "$u" | tr 'a-z' 'A-Z') ausente: gere o arquivo de variáveis com scripts/gerar_env.sh"; return 1; }
        _cli sh -c "rm -rf /dados/$u/* /dados/$u/.[!.]*" >/dev/null 2>&1
        saida="$(MENSAGEIRO_SENHA="$senha" scripts/registrar_usuario.sh "$u" 2>&1)" \
            || { echo "registro de $u falhou:"; printf '%s\n' "$saida"; return 1; }
        _cli test -s "/dados/$u/chaves.enc" && _cli test -s "/dados/$u/certificado.pem" \
            || { echo "$u: faltam chaves.enc ou certificado.pem depois do registro"; return 1; }
    done
    _cli touch "/tmp/.registro-$$"   # os testes seguintes reaproveitam este registro (mesma execução)
    diretorio="$(MENSAGEIRO_SENHA="$(_senha_reg alice)" MSYS_NO_PATHCONV=1 \
        docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py diretorio --como alice 2>&1)"
    for u in $_REG_USUARIOS; do
        printf '%s\n' "$diretorio" | grep -qx "$u" || { echo "$u não aparece no diretório: $diretorio"; return 1; }
    done
}

AC_015_3_troca_mensagens_nos_dois_sentidos() {
    _garantir_registro || return 1
    local t1 t2 saida
    _esvazia alice; _esvazia bruno
    t1="$(_texto_unico)"; t2="$(_texto_unico)"
    # alice -> bruno
    saida="$(_enviar_cli alice bruno "$t1")" || { echo "alice não enviou a bruno: $saida"; return 1; }
    saida="$(_receber_cli bruno)" || { echo "bruno não recebeu: $saida"; return 1; }
    printf '%s\n' "$saida" | grep -qF "alice: $t1" || { echo "bruno não leu a mensagem de alice: $saida"; return 1; }
    # bruno -> alice
    saida="$(_enviar_cli bruno alice "$t2")" || { echo "bruno não enviou a alice: $saida"; return 1; }
    saida="$(_receber_cli alice)" || { echo "alice não recebeu: $saida"; return 1; }
    printf '%s\n' "$saida" | grep -qF "bruno: $t2" || { echo "alice não leu a mensagem de bruno: $saida"; return 1; }
}

AC_018_6_servidor_guarda_so_dados_publicos_ou_cifrados() {
    _garantir_registro || return 1
    local t saida
    t="$(_texto_unico)"
    _enviar_cli alice bruno "$t" >/dev/null || { echo "alice não enviou"; return 1; }
    # (a) o volume do servidor (visto no cliente) não tem chave privada nem o texto da mensagem
    saida="$(_cli sh -c 'grep -rlE "PRIVATE KEY|ENCRYPTED PRIVATE" /simulacao/servidor 2>/dev/null; true')"
    [ -z "$saida" ] || { echo "material de chave privada no volume do servidor: $saida"; return 1; }
    saida="$(_cli sh -c 'find /simulacao/servidor -type f \( -name "*.key" -o -name "chaves.enc" -o -name "estado.enc" -o -name "*.pem" \) 2>/dev/null')"
    [ -z "$saida" ] || { echo "arquivos de chave no volume do servidor: $saida"; return 1; }
    saida="$(_cli grep -rlF -e "$t" /simulacao/servidor 2>/dev/null)"
    [ -z "$saida" ] || { echo "o texto da mensagem está no servidor: $saida"; return 1; }
    # (b) os pacotes guardados só têm os campos públicos do contrato
    saida="$(_cli python -I - <<'PY' 2>&1
import glob, json
ok = {"corpo", "assinatura_ed25519", "assinatura_p256"}
corpo_ok = {"tipo", "versao", "id", "ed25519_pub", "x25519_pub", "certificado_pem", "publicado_em"}
arqs = glob.glob("/simulacao/servidor/pacotes/*.json")
assert arqs, "nenhum pacote no servidor"
for a in arqs:
    p = json.load(open(a))
    assert set(p) == ok, (a, sorted(p))
    assert set(p["corpo"]) == corpo_ok, (a, sorted(p["corpo"]))
    assert "PRIVATE" not in json.dumps(p)
print("ok")
PY
)"
    [ "${saida##*$'\n'}" = "ok" ] || { echo "$saida"; return 1; }
    # (c) o contêiner do servidor não tem biblioteca de criptografia, segredo de usuário nem da AC
    MSYS_NO_PATHCONV=1 docker compose exec -T servidor python -I -c 'import cryptography' >/dev/null 2>&1 \
        && { echo "o servidor tem a biblioteca cryptography instalada"; return 1; }
    MSYS_NO_PATHCONV=1 docker compose exec -T servidor grep -qE '^[[:space:]]*(import|from)[[:space:]]+(cryptography|Crypto|nacl|ssl|OpenSSL)' /app/app.py \
        && { echo "app.py do servidor importa biblioteca de criptografia"; return 1; }
    saida="$(MSYS_NO_PATHCONV=1 docker compose exec -T servidor env | tr -d '\r' | grep -E '^SENHA_|^MENSAGEIRO_SENHA=|^MATRICULA=' | cut -d= -f1)"
    [ -z "$saida" ] || { echo "o ambiente do servidor tem segredos que não são dele: $saida"; return 1; }
    return 0
}
