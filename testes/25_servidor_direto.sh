#!/usr/bin/env bash
# Grupo "Servidor direto" (Etapa 3, REQ-006 e ADR-003): requisições montadas à mão contra o `servidor`,
# sem passar pelo proxy, para provar os três portões (token, SUCCESS, CN).
# Carregado por testar.sh; cada função AC_* é um teste (código 0 = OK).
#
# Onde cada requisição sai:
#  - token inválido ou ausente e cabeçalhos forjados: do contêiner `cliente` (http://servidor:8000), como
#    um atacante dentro da rede que não conhece o segredo do proxy;
#  - requisições com o token CERTO (para provar os portões seguintes): de dentro do próprio `servidor`
#    (127.0.0.1:8000), onde o PROXY_TOKEN já existe; o segredo nunca passa pela linha de comando.
# O teste de `curl`/`openssl` no `ac` e o de PROXY_TOKEN ausente do `cliente` também vivem aqui.
GRUPO_ARQUIVO="Servidor direto"

# _srv_chama <cliente|servidor> <MÉTODO> <caminho> <headers em JSON> [corpo JSON]
# Imprime "<status> <erro|ok>". No valor de header, "@TOKEN" vira o PROXY_TOKEN (só dentro do servidor).
_srv_chama() {
    local onde="$1" metodo="$2" caminho="$3" headers="$4" corpo="${5:-}"
    local url="http://servidor:8000"
    [ "$onde" = servidor ] && url="http://127.0.0.1:8000"
    MSYS_NO_PATHCONV=1 docker compose exec -T "$onde" python -I - "$metodo" "$url$caminho" "$headers" "$corpo" <<'PY' 2>&1 | tr -d '\r'
import json, os, sys, urllib.request, urllib.error
metodo, url, headers, corpo = sys.argv[1:5]
h = {k: (os.environ.get("PROXY_TOKEN", "") if v == "@TOKEN" else v) for k, v in json.loads(headers).items()}
dados = corpo.encode() if corpo else None
if dados:
    h.setdefault("Content-Type", "application/json")
req = urllib.request.Request(url, data=dados, headers=h, method=metodo)
try:
    r = urllib.request.urlopen(req, timeout=10)
    print(r.status, "ok")
except urllib.error.HTTPError as e:
    try:
        erro = json.loads(e.read().decode()).get("erro", "?")
    except Exception:
        erro = "?"
    print(e.code, erro)
except Exception as e:  # sem resposta HTTP
    print("sem-resposta", type(e).__name__)
PY
}

# Cabeçalhos legítimos de Alice (como o nginx os definiria), com o token certo.
_H_ALICE='{"X-Proxy-Token":"@TOKEN","X-Cliente-Verify":"SUCCESS","X-Cliente-DN":"CN=alice,O=Rede Cerrado Saude,C=BR","X-Cliente-CN":"alice"}'

# Os testes precisam do servidor respondendo na 8000 interna.
_servidor_pronto() {
    local i r
    for i in 1 2 3 4 5 6 7 8 9 10; do
        r="$(_srv_chama servidor GET /saude "$_H_ALICE" 2>&1 | tail -1)"
        [ "$r" = "200 ok" ] && return 0
        sleep 1
    done
    echo "o servidor não respondeu 200 em /saude com os cabeçalhos legítimos: ${r:-nada}"
    return 1
}

AC_006_1_proxy_token_ausente_do_ambiente_do_cliente_e_das_imagens() {
    local env_cliente
    env_cliente="$(MSYS_NO_PATHCONV=1 docker compose exec -T cliente env 2>/dev/null | tr -d '\r')"
    echo "$env_cliente" | grep -q '^PROXY_TOKEN=' && { echo "PROXY_TOKEN existe no ambiente do cliente (ADR-003)"; return 1; }
    echo "$env_cliente" | grep -qE '^SENHA_(RAIZ|INTERMEDIARIA|CHAVE_SERVIDOR)=' && { echo "segredo da AC ou do proxy no ambiente do cliente"; return 1; }
    # O ambiente do servidor TEM o token (controle positivo: o teste enxerga a variável quando ela existe).
    MSYS_NO_PATHCONV=1 docker compose exec -T servidor sh -c '[ -n "$PROXY_TOKEN" ]' \
        || { echo "controle: o servidor deveria ter o PROXY_TOKEN no ambiente"; return 1; }
    # Nenhuma imagem carrega o valor do token no histórico de construção.
    local img
    for img in cliente servidor proxy; do
        MSYS_NO_PATHCONV=1 docker compose images -q "$img" 2>/dev/null | head -1 | xargs -r docker history --no-trunc --format '{{.CreatedBy}}' 2>/dev/null \
            | grep -q "PROXY_TOKEN=" && { echo "a imagem de $img traz PROXY_TOKEN= no histórico"; return 1; }
    done
    return 0
}

AC_006_2_token_ausente_ou_invalido_e_recusado_pelo_servidor() {
    _servidor_pronto || return 1
    local r
    r="$(_srv_chama cliente GET /saude '{"X-Cliente-Verify":"SUCCESS","X-Cliente-DN":"CN=alice,O=x,C=BR","X-Cliente-CN":"alice"}' | tail -1)"
    [ "$r" = "403 proxy_nao_autenticado" ] || { echo "sem token: $r"; return 1; }
    r="$(_srv_chama cliente GET /saude '{"X-Proxy-Token":"token-errado","X-Cliente-Verify":"SUCCESS","X-Cliente-DN":"CN=alice,O=x,C=BR","X-Cliente-CN":"alice"}' | tail -1)"
    [ "$r" = "403 proxy_nao_autenticado" ] || { echo "token inválido: $r"; return 1; }
    r="$(_srv_chama cliente GET /saude '{"X-Proxy-Token":"","X-Cliente-Verify":"SUCCESS","X-Cliente-DN":"CN=alice,O=x,C=BR","X-Cliente-CN":"alice"}' | tail -1)"
    [ "$r" = "403 proxy_nao_autenticado" ] || { echo "token vazio: $r"; return 1; }
}

AC_006_2_verificacao_diferente_de_success_e_recusada() {
    _servidor_pronto || return 1
    local v r
    for v in FAILED NONE "FAILED:certificate has expired" success Success ""; do
        r="$(_srv_chama servidor GET /saude "{\"X-Proxy-Token\":\"@TOKEN\",\"X-Cliente-Verify\":\"$v\",\"X-Cliente-DN\":\"CN=alice,O=x,C=BR\",\"X-Cliente-CN\":\"alice\"}" | tail -1)"
        [ "$r" = "403 cliente_nao_verificado" ] || { echo "X-Cliente-Verify='$v': esperava 403 cliente_nao_verificado, recebi: $r"; return 1; }
    done
}

AC_006_3_requisicao_sem_o_cabecalho_de_verificacao_e_recusada() {
    _servidor_pronto || return 1
    local r
    r="$(_srv_chama servidor GET /saude '{"X-Proxy-Token":"@TOKEN","X-Cliente-DN":"CN=alice,O=x,C=BR","X-Cliente-CN":"alice"}' | tail -1)"
    [ "$r" = "403 cliente_nao_verificado" ] || { echo "sem X-Cliente-Verify: $r"; return 1; }
    r="$(_srv_chama servidor GET /pacotes '{"X-Proxy-Token":"@TOKEN"}' | tail -1)"
    [ "$r" = "403 cliente_nao_verificado" ] || { echo "só com o token: $r"; return 1; }
}

AC_006_3_cn_ausente_invalido_ou_diferente_do_dn_e_recusado() {
    _servidor_pronto || return 1
    local r
    # controle positivo: cabeçalhos coerentes passam
    r="$(_srv_chama servidor GET /saude "$_H_ALICE" | tail -1)"
    [ "$r" = "200 ok" ] || { echo "controle positivo falhou: $r"; return 1; }
    # CN forjado diferente do DN
    r="$(_srv_chama servidor GET /saude '{"X-Proxy-Token":"@TOKEN","X-Cliente-Verify":"SUCCESS","X-Cliente-DN":"CN=alice,O=x,C=BR","X-Cliente-CN":"bruno"}' | tail -1)"
    [ "$r" = "403 identidade_invalida" ] || { echo "CN ≠ DN: $r"; return 1; }
    # CN ausente
    r="$(_srv_chama servidor GET /saude '{"X-Proxy-Token":"@TOKEN","X-Cliente-Verify":"SUCCESS","X-Cliente-DN":"CN=alice,O=x,C=BR"}' | tail -1)"
    [ "$r" = "403 identidade_invalida" ] || { echo "CN ausente: $r"; return 1; }
    # CN fora do padrão de identificadores
    r="$(_srv_chama servidor GET /saude '{"X-Proxy-Token":"@TOKEN","X-Cliente-Verify":"SUCCESS","X-Cliente-DN":"CN=../etc,O=x,C=BR","X-Cliente-CN":"../etc"}' | tail -1)"
    [ "$r" = "403 identidade_invalida" ] || { echo "CN fora do padrão: $r"; return 1; }
}

AC_015_1_ac_tem_openssl_e_o_que_os_testes_usam_existe_onde_rodam() {
    # Os testes de transporte rodam `openssl s_client` dentro do ac: ele precisa ter openssl.
    MSYS_NO_PATHCONV=1 docker compose exec -T ac openssl version >/dev/null 2>&1 \
        || { echo "o serviço ac não tem openssl"; return 1; }
    # curl: só é exigido no ac se algum teste o usar (linhas que não são comentário, contando as dos testes).
    # (este arquivo fica fora da varredura: ele só cita a palavra em mensagens.)
    if grep -hE '^[^#]*(^|[[:space:]|;(`])curl[[:space:]]' "$RAIZ"/testes/*.sh | grep -v 'echo "algum teste usa curl' | grep -q .; then
        MSYS_NO_PATHCONV=1 docker compose exec -T ac sh -c 'command -v curl' >/dev/null 2>&1 \
            || { echo "algum teste usa curl, mas o ac não tem curl (usar o cliente ou instalar na imagem do ac)"; return 1; }
    fi
    # As requisições forjadas ao servidor saem do cliente, que precisa de Python (urllib).
    MSYS_NO_PATHCONV=1 docker compose exec -T cliente python -I -c 'import urllib.request' >/dev/null 2>&1 \
        || { echo "o cliente não executa Python"; return 1; }
}
