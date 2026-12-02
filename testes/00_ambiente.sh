#!/usr/bin/env bash
# Grupo "Ambiente" (Etapa 1, REQ-001): compose, rede, porta, alias, volumes.
# Carregado por testar.sh; cada função AC_* é um teste (código 0 = OK).
# Pré-condição: `docker compose up -d` já foi executado na raiz do repositório.
GRUPO_ARQUIVO="Ambiente"

_servicos_esperados="ac proxy servidor cliente"

# Serviços em execução, um por linha.
_em_execucao() { docker compose ps --status running --services 2>/dev/null | sort; }

AC_001_1_quatro_servicos_em_execucao() {
    local atual esperado
    atual="$(_em_execucao | tr '\n' ' ' | sed 's/ $//')"
    esperado="$(printf '%s\n' $_servicos_esperados | sort | tr '\n' ' ' | sed 's/ $//')"
    [ "$atual" = "$esperado" ] || {
        echo "esperado: $esperado"
        echo "em execução: ${atual:-nenhum}"
        return 1
    }
}

AC_001_2_servicos_na_rede_mensageiro() {
    local s id redes
    for s in $_servicos_esperados; do
        id="$(docker compose ps -q "$s")"
        [ -n "$id" ] || { echo "serviço $s sem contêiner"; return 1; }
        redes="$(docker inspect -f '{{range $n, $_ := .NetworkSettings.Networks}}{{$n}} {{end}}' "$id")"
        # O nome da rede vem de REDE_MENSAGEIRO (padrão oficial "mensageiro"; uma por worktree).
        [ "$redes" = "${REDE_MENSAGEIRO:-mensageiro} " ] || { echo "$s está nas redes: $redes (esperado só '${REDE_MENSAGEIRO:-mensageiro}')"; return 1; }
    done
}

AC_001_3_somente_8443_do_proxy_publicada() {
    local s id publicadas
    # Todas as portas publicadas no hospedeiro (IPv4 e IPv6 contam como uma só), de todos os serviços.
    publicadas=""
    for s in $_servicos_esperados; do
        id="$(docker compose ps -q "$s")"
        [ -n "$id" ] || { echo "serviço $s sem contêiner"; return 1; }
        publicadas="$publicadas$(docker inspect -f '{{range $p, $b := .NetworkSettings.Ports}}{{range $b}}'"$s"':{{$p}}->{{.HostPort}}
{{end}}{{end}}' "$id")
"
    done
    publicadas="$(echo "$publicadas" | grep . | sort -u | xargs)"
    # Só a 8443 do proxy é publicada; no hospedeiro ela sai em PORTA_PROXY (padrão oficial 8443).
    [ "$publicadas" = "proxy:8443/tcp->${PORTA_PROXY:-8443}" ] || {
        echo "portas publicadas: ${publicadas:-nenhuma} (esperado: proxy:8443/tcp->${PORTA_PROXY:-8443})"
        return 1
    }
}

AC_001_4_servidor_so_com_exposicao_interna() {
    local id exposta publicada
    id="$(docker compose ps -q servidor)"
    [ -n "$id" ] || { echo "serviço servidor sem contêiner"; return 1; }
    exposta="$(docker inspect -f '{{range $p, $_ := .Config.ExposedPorts}}{{$p}} {{end}}' "$id" | xargs)"
    [ "$exposta" = "8000/tcp" ] || { echo "ExposedPorts do servidor: ${exposta:-nenhuma} (esperado 8000/tcp)"; return 1; }
    publicada="$(docker inspect -f '{{range $p, $b := .NetworkSettings.Ports}}{{if $b}}{{$p}} {{end}}{{end}}' "$id" | xargs)"
    [ -z "$publicada" ] || { echo "servidor publica portas no hospedeiro: $publicada"; return 1; }
    # Declaração no compose: "expose" presente e "ports" ausente no serviço.
    docker compose config 2>/dev/null | awk '
        /^  servidor:/ {s=1; next}
        s && /^  [a-z_]+:/ {s=0}
        s && /^    ports:/ {p=1}
        s && /^    expose:/ {e=1}
        END {exit !(e && !p)}' || { echo "compose: servidor deve ter 'expose' e não 'ports'"; return 1; }
}

AC_001_5_alias_mensageiro_lab_resolve_para_o_proxy() {
    local alias_ip proxy_ip
    alias_ip="$(docker compose exec -T cliente getent hosts mensageiro.lab | awk '{print $1}')"
    proxy_ip="$(docker compose exec -T cliente getent hosts proxy | awk '{print $1}')"
    [ -n "$alias_ip" ] || { echo "mensageiro.lab não resolve no cliente"; return 1; }
    [ "$alias_ip" = "$proxy_ip" ] || { echo "mensageiro.lab=$alias_ip mas proxy=$proxy_ip"; return 1; }
}

AC_001_6_cliente_resolve_o_servidor_pelo_nome() {
    local ip
    ip="$(docker compose exec -T cliente getent hosts servidor | awk '{print $1}')"
    [ -n "$ip" ] || { echo "o nome 'servidor' não resolve dentro do cliente"; return 1; }
}

AC_001_7_servidor_inacessivel_do_hospedeiro() {
    # 1) nenhuma porta do servidor mapeada para o hospedeiro;
    if [ -n "$(docker inspect -f '{{range $p, $b := .NetworkSettings.Ports}}{{range $b}}x{{end}}{{end}}' "$(docker compose ps -q servidor)")" ]; then
        echo "o servidor tem porta publicada no hospedeiro"
        return 1
    fi
    # 2) conexão direta à 8000 do hospedeiro falha (a única publicada é a 8443 do proxy);
    if (exec 3<>/dev/tcp/127.0.0.1/8000) 2>/dev/null; then
        echo "127.0.0.1:8000 aceitou conexão a partir do hospedeiro"
        return 1
    fi
    # 3) o nome interno não resolve fora da rede do compose.
    if getent hosts servidor >/dev/null 2>&1 || ping -n 1 -w 500 servidor >/dev/null 2>&1; then
        echo "o nome 'servidor' resolve no hospedeiro"
        return 1
    fi
    return 0
}

AC_001_8_cliente_em_execucao_continua() {
    local id cmd
    id="$(docker compose ps -q cliente)"
    [ -n "$id" ] || { echo "serviço cliente sem contêiner"; return 1; }
    [ "$(docker inspect -f '{{.State.Running}}' "$id")" = "true" ] || { echo "cliente não está em execução"; return 1; }
    cmd="$(docker inspect -f '{{range .Config.Cmd}}{{.}} {{end}}' "$id" | xargs)"
    [ "$cmd" = "sleep infinity" ] || { echo "comando do cliente: $cmd (esperado: sleep infinity)"; return 1; }
    docker compose exec -T cliente true || { echo "docker compose exec no cliente falhou"; return 1; }
}

AC_001_9_volumes_nomeados_existem() {
    local v faltam=""
    local declarados existentes
    declarados="$(docker compose config --volumes 2>/dev/null)"
    existentes="$(docker volume ls --format '{{.Name}}')"
    for v in ac_dados servidor_dados dados_alice dados_bruno dados_eva; do
        echo "$declarados" | grep -qx "$v" || { faltam="$faltam $v(não declarado)"; continue; }
        echo "$existentes" | grep -Eq "(^|_)${v}$" || faltam="$faltam $v(não criado)"
    done
    [ -z "$faltam" ] || { echo "volumes com problema:$faltam"; return 1; }
}
