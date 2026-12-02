#!/usr/bin/env bash
# Grupo "Clone limpo" (REQ-015, AC-015.7; REQ-001, AC-001.1): o repositório, clonado do zero, sobe com build e
# passa em todos os testes sem nenhum passo manual além de gerar o arquivo de variáveis.
# Carregado por testar.sh. Este teste NÃO entra na execução completa (SO_POR_FILTRO=1): ele sobe uma segunda
# pilha e roda o testar.sh inteiro nela; por isso só roda com `./testar.sh --so AC_015_7`.
#
# A segunda pilha é isolada da pilha em uso: projeto, rede e porta próprios (não toca na 8443), e o clone vive
# numa pasta temporária que é apagada no fim (a pilha também: down -v).
GRUPO_ARQUIVO="Clone limpo"
SO_POR_FILTRO=1

# Lista de termos da regra definitiva, mantida no hook local (fora do repositório): o padrão é lido do
# `.git/hooks/commit-msg` do repositório de origem. Vazio se o hook não existir ou não tiver o padrão.
_padrao_do_hook() {
    local hook
    hook="$(git -C "$RAIZ" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)/hooks/commit-msg"
    [ -f "$hook" ] || return 0
    grep -oE "grep -qiE '[^']+'" "$hook" | head -1 | sed -E "s/^grep -qiE '//; s/'\$//"
}

AC_015_7_clone_limpo_sobe_com_build_e_aprova_todos_os_testes() {
    local base repo rc=0 saida commit
    local projeto="zt-clonelimpo" rede="mensageiro-clonelimpo" porta="8460"
    base="$(mktemp -d "${TMPDIR:-/tmp}/clone-limpo.XXXXXX")" || { echo "não criou a pasta temporária"; return 1; }
    repo="$base/repo"
    # Ambiente do clone, explícito: o testador de fora exporta REDE_MENSAGEIRO e PORTA_PROXY, e o ambiente do
    # shell vence o arquivo de variáveis; sem isto o clone reaproveitaria a pilha de fora.
    _no_clone() { (cd "$repo" && env REDE_MENSAGEIRO="$rede" PORTA_PROXY="$porta" COMPOSE_PROJECT_NAME="$projeto" "$@"); }

    git clone -q --local "$RAIZ" "$repo" 2>&1 || { echo "git clone falhou"; rm -rf "$base"; return 1; }
    commit="$(git -C "$repo" rev-parse --short HEAD)"
    echo "clone limpo do commit $commit"

    # (1) o clone não traz segredo, chave, volume, PDF nem material pessoal versionado
    saida="$(git -C "$repo" ls-files | grep -E '(^|/)\.env$|\.key$|\.pem$|\.pdf$|^Outras Atividades/|^volumes/' || true)"
    [ -z "$saida" ] || { echo "arquivos que não deveriam estar versionados: $saida"; rm -rf "$base"; return 1; }
    # (2) nenhum commit traz termo da regra definitiva (o padrão do hook inclui o trailer de coautoria)
    local padrao
    padrao="$(_padrao_do_hook)"
    if [ -z "$padrao" ]; then
        echo "aviso: hook local commit-msg ausente ou sem padrão; checagem dos termos do histórico pulada"
    else
        saida="$(git -C "$repo" log --all --format='%an %ae %cn %ce%n%B' | grep -ciE "$padrao" || true)"
        [ "$saida" = "0" ] || { echo "histórico com termo da regra definitiva: $saida linha(s)"; rm -rf "$base"; return 1; }
    fi
    # (3) só o arquivo de variáveis é gerado à mão: gera, e isola projeto, rede e porta do clone
    [ ! -e "$repo/.env" ] || { echo "o clone já tinha .env"; rm -rf "$base"; return 1; }
    (cd "$repo" && scripts/gerar_env.sh >/dev/null 2>&1) || { echo "scripts/gerar_env.sh falhou no clone"; rm -rf "$base"; return 1; }
    sed -i -e "s/^REDE_MENSAGEIRO=.*/REDE_MENSAGEIRO=$rede/" -e "s/^COMPOSE_PROJECT_NAME=.*/COMPOSE_PROJECT_NAME=$projeto/" \
        -e "s/^PORTA_PROXY=.*/PORTA_PROXY=$porta/" "$repo/.env"

    # (4) sobe com build e roda a suíte completa do clone (sem este teste, que é só por filtro)
    if ! saida="$(_no_clone docker compose up -d --build 2>&1)"; then
        echo "docker compose up -d --build falhou no clone:"; printf '%s\n' "$saida" | tail -15
        _no_clone docker compose down -v >/dev/null 2>&1; rm -rf "$base"; return 1
    fi
    saida="$(_no_clone ./testar.sh 2>&1)" || rc=1
    local resumo
    resumo="$(printf '%s\n' "$saida" | grep -E '[0-9]+/[0-9]+ testes aprovados' | tail -1)"
    if [ "$rc" -eq 0 ]; then
        # "N/N": todos aprovados
        local n m
        n="${resumo%%/*}"; m="${resumo#*/}"; m="${m%% *}"
        [ -n "$n" ] && [ "$n" = "$m" ] || { echo "resumo inesperado: ${resumo:-nenhum}"; rc=1; }
    fi
    if [ "$rc" -ne 0 ]; then
        echo "o testar.sh do clone não aprovou tudo: ${resumo:-sem resumo}"
        printf '%s\n' "$saida" | grep -E '^FALHOU' -A3 | head -40
    else
        echo "clone limpo: $resumo"
    fi
    # (5) limpeza: derruba a segunda pilha e apaga o clone
    _no_clone docker compose down -v >/dev/null 2>&1
    rm -rf "$base"
    return "$rc"
}
