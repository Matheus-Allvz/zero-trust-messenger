#!/usr/bin/env bash
# Harness de testes do Mensageiro Seguro.
#   ./testar.sh                 roda todos os testes de testes/*.sh
#   ./testar.sh --so AC_001_1   roda só as funções cujo nome começa com o prefixo
# Cada teste imprime OK ou FALHOU; no fim imprime "N/M testes aprovados".
# Sai com código != 0 se algum teste falhar ou se o filtro não achar nenhum teste.
set -u

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$RAIZ"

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

# Carrega cada arquivo em ordem e registra as funções AC_* que ele definiu, na ordem do arquivo.
FUNCOES=()
declare -A GRUPOS=()
for arq in "$RAIZ"/testes/*.sh; do
    [ -f "$arq" ] || continue
    antes="$(declare -F | awk '{print $3}' | grep '^AC_' | sort)"
    # shellcheck disable=SC1090
    GRUPO_ARQUIVO=""
    source "$arq"
    depois="$(declare -F | awk '{print $3}' | grep '^AC_' | sort)"
    novas="$(comm -13 <(printf '%s\n' "$antes") <(printf '%s\n' "$depois") | sort -V)"
    while IFS= read -r f; do
        if [ -n "$f" ]; then FUNCOES+=("$f"); GRUPOS[$f]="$GRUPO_ARQUIVO"; fi
    done <<< "$novas"
done

SELECIONADAS=()
for f in "${FUNCOES[@]}"; do
    # Prefixo exato por bloco: AC_001_1 casa AC_001_1_... mas não AC_001_10_...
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
