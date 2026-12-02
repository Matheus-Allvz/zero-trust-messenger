#!/usr/bin/env bash
# Harness de testes do Mensageiro Seguro.
#   ./testar.sh                 roda todos os testes de testes/*.sh
#   ./testar.sh --so AC_001_1   roda só as funções cujo nome começa com o prefixo
#   ./testar.sh --so AC_015_7   clone limpo do repositório, numa segunda pilha isolada (só com --so)
# Cada teste imprime OK ou FALHOU; no fim imprime "N/M testes aprovados".
# Sai com código != 0 se algum teste falhar ou se o filtro não achar nenhum teste.
set -u

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$RAIZ"

FILTRO=""
if [ "${1:-}" = "--so" ]; then
    FILTRO="${2:-}"
    if [ -z "$FILTRO" ]; then
        echo "uso: ./testar.sh [--so <prefixo>]" >&2
        exit 2
    fi
elif [ $# -gt 0 ]; then
    echo "uso: ./testar.sh [--so <prefixo>]" >&2
    exit 2
fi

# Execução completa: garante o arquivo de variáveis (segredos aleatórios, fora do Git) e o ambiente no ar.
# Com --so o ambiente não é mexido. Nada disso imprime segredo.
if [ -z "$FILTRO" ]; then
    if [ ! -f "$RAIZ/.env" ]; then
        echo "arquivo de variáveis ausente: gerando com scripts/gerar_env.sh" >&2
        scripts/gerar_env.sh >/dev/null || { echo "scripts/gerar_env.sh falhou" >&2; exit 1; }
    fi
    docker compose up -d >/dev/null 2>&1 || { echo "docker compose up -d falhou" >&2; exit 1; }
fi

# Lê do arquivo de variáveis só o que os testes precisam (nome da rede e porta do proxy), sem carregar
# nenhum segredo no ambiente do testador. O ambiente já definido tem prioridade.
_le_variavel() {
    local nome="$1" valor
    [ -n "${!nome:-}" ] && return 0
    [ -f "$RAIZ/.env" ] || return 0
    valor="$(grep -E "^${nome}=" "$RAIZ/.env" | tail -1 | cut -d= -f2- | tr -d '\r')"
    [ -z "$valor" ] || export "$nome=$valor"
}
_le_variavel REDE_MENSAGEIRO
_le_variavel PORTA_PROXY

TOTAL=0
APROVADOS=0

# teste "<nome>" <comando...>: roda o comando; código 0 = OK.
teste() {
    local nome="$1"
    shift
    TOTAL=$((TOTAL + 1))
    local saida
    if saida="$("$@" 2>&1)"; then
        APROVADOS=$((APROVADOS + 1))
        echo "OK      $nome"
    else
        echo "FALHOU  $nome"
        if [ -n "$saida" ]; then
            printf '%s\n' "$saida" | sed 's/^/        | /'
        fi
    fi
}

grupo() { echo; echo "== $1 =="; }

# Carrega cada arquivo em ordem e registra as funções AC_* que ele definiu. Dentro de um arquivo a ordem é a
# alfabética natural (sort -V); um arquivo que dependa de sequência (ex.: ataques, em que a revogação da Eva
# vem antes do último cenário) declara ORDEM_DE_DEFINICAO=1 e roda na ordem em que as funções aparecem nele.
FUNCOES=()
declare -A GRUPOS=()
declare -A SO_FILTRADO=()   # testes que só rodam com --so (ex.: clone limpo, que sobe uma segunda pilha)
for arq in "$RAIZ"/testes/*.sh; do
    [ -f "$arq" ] || continue
    antes="$(declare -F | awk '{print $3}' | grep '^AC_' | sort)"
    # shellcheck disable=SC1090
    GRUPO_ARQUIVO=""
    ORDEM_DE_DEFINICAO=0
    SO_POR_FILTRO=0
    source "$arq"
    depois="$(declare -F | awk '{print $3}' | grep '^AC_' | sort)"
    if [ "$ORDEM_DE_DEFINICAO" = "1" ]; then
        novas="$(grep -oE '^AC_[A-Za-z0-9_]+' "$arq")"
    else
        novas="$(comm -13 <(printf '%s\n' "$antes") <(printf '%s\n' "$depois") | sort -V)"
    fi
    while IFS= read -r f; do
        if [ -n "$f" ]; then
            FUNCOES+=("$f"); GRUPOS[$f]="$GRUPO_ARQUIVO"
            [ "$SO_POR_FILTRO" = "1" ] && SO_FILTRADO[$f]=1
        fi
    done <<< "$novas"
done

SELECIONADAS=()
for f in "${FUNCOES[@]}"; do
    # Prefixo exato por bloco: AC_001_1 casa AC_001_1_... mas não AC_001_10_...
    # Teste marcado SO_POR_FILTRO=1 não entra na execução completa (só com --so <prefixo>).
    if [ -z "$FILTRO" ] && [ -n "${SO_FILTRADO[$f]:-}" ]; then continue; fi
    if [ -z "$FILTRO" ] || [ "$f" = "$FILTRO" ] || [[ "$f" == "${FILTRO}_"* ]]; then
        SELECIONADAS+=("$f")
    fi
done

if [ "${#SELECIONADAS[@]}" -eq 0 ]; then
    echo "Nenhum teste encontrado${FILTRO:+ para o prefixo '$FILTRO'}." >&2
    echo "0/0 testes aprovados"
    exit 1
fi

# Execução completa: começa recriando a AC do zero (AC-015.1). Com --so não mexe no ambiente.
if [ -z "$FILTRO" ]; then
    grupo "Preparação"
    teste "AC_015_1_recria_a_ac_do_zero_no_inicio" scripts/inicializar_pki.sh --recriar
fi

GRUPO_ATUAL=""
for f in "${SELECIONADAS[@]}"; do
    if [ "${GRUPOS[$f]}" != "$GRUPO_ATUAL" ]; then
        GRUPO_ATUAL="${GRUPOS[$f]}"
        [ -n "$GRUPO_ATUAL" ] && grupo "$GRUPO_ATUAL"
    fi
    teste "$f" "$f"
done

echo
echo "$APROVADOS/$TOTAL testes aprovados"
[ "$APROVADOS" -eq "$TOTAL" ]
