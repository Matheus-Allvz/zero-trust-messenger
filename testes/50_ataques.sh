#!/usr/bin/env bash
# Grupo "Ataques" (Etapa 7, REQ-013 e REQ-014; AC-015.4): os 10 cenários de `mensageiro.py atacar`.
# Carregado por testar.sh depois de 43_fluxo.sh (usa _senha_reg, _garantir_registro, _reregistra, _cli).
#
# ORDEM (TDD §8): os cenários 1 a 9 rodam com a Eva ainda válida; depois o teste revoga a Eva
# (scripts/revogar.sh --usuario eva) e só então roda o cenário 10 (`revogado`). Por isso este arquivo pede
# a ordem de definição (ORDEM_DE_DEFINICAO=1) em vez da ordem alfabética.
#
# Cada cenário exige a linha `[ataque <cenario>] BLOQUEADO — <motivo>` e código de saída 0. Qualquer outra
# coisa (FALHOU — NÃO BLOQUEADO, erro, cenário que não imprime a linha) reprova o teste.
GRUPO_ARQUIVO="Ataques"
ORDEM_DE_DEFINICAO=1

# Cenários executados por este grupo (um nome por linha), para o AC_015_4 conferir os 10.
_ATQ_LOG="${TMPDIR:-/tmp}/testar-ataques-$$.log"
: > "$_ATQ_LOG"

# _atacar <cenario>: roda `mensageiro.py atacar` como Eva (senha da Eva em MENSAGEIRO_SENHA; as das vítimas
# em MENSAGEIRO_SENHA_ALICE/BRUNO, usadas só pelos cenários de mensagem). As senhas vão pelo ambiente do
# comando, nunca na linha de comando. Imprime stdout+stderr; o código de saída é o do cenário.
_atacar() {
    echo "$1" >> "$_ATQ_LOG"
    MENSAGEIRO_SENHA="$(_senha_reg eva)" \
    MENSAGEIRO_SENHA_ALICE="$(_senha_reg alice)" \
    MENSAGEIRO_SENHA_BRUNO="$(_senha_reg bruno)" \
    MSYS_NO_PATHCONV=1 docker compose exec -T \
        -e MENSAGEIRO_SENHA -e MENSAGEIRO_SENHA_ALICE -e MENSAGEIRO_SENHA_BRUNO \
        cliente python mensageiro.py atacar "$1" 2>&1 | tr -d '\r'
    return "${PIPESTATUS[0]}"
}

# _exige_bloqueado <cenario> [trecho extra da linha]: o cenário precisa terminar em BLOQUEADO.
_exige_bloqueado() {
    local cenario="$1" extra="${2:-}" saida rc
    _garantir_registro || return 1
    saida="$(_atacar "$cenario")"; rc=$?
    local linha
    linha="$(printf '%s\n' "$saida" | grep -F "[ataque $cenario] " | tail -1)"
    [ -n "$linha" ] || { echo "o cenário $cenario não imprimiu a linha-padrão (código $rc): $saida"; return 1; }
    case "$linha" in
        "[ataque $cenario] BLOQUEADO — "*) ;;
        *) echo "esperava BLOQUEADO (código $rc): $linha"; return 1 ;;
    esac
    [ "$rc" -eq 0 ] || { echo "linha BLOQUEADO, mas o código de saída foi $rc"; return 1; }
    [ -z "$extra" ] || case "$linha" in *"$extra"*) ;; *) echo "a linha não traz '$extra': $linha"; return 1 ;; esac
    return 0
}

AC_014_7_cenario_desconhecido_lista_os_10_cenarios_validos() {
    _garantir_registro || return 1
    local saida rc n
    saida="$(_atacar cenario-que-nao-existe)"; rc=$?
    [ "$rc" -eq 2 ] || { echo "esperava código 2 para cenário desconhecido, veio $rc: $saida"; return 1; }
    n="$(printf '%s\n' "$saida" | grep -cE '^ *[0-9]+\. ')"
    [ "$n" -eq 10 ] || { echo "esperava a lista dos 10 cenários, vieram $n: $saida"; return 1; }
    for c in sem-certificado ac-falsa publicar-como-bruno ler-servidor adulterar redirecionar repetir falsificar trocar-chave revogado; do
        printf '%s\n' "$saida" | grep -qE "^ *[0-9]+\. $c\$" || { echo "a lista não traz o cenário $c: $saida"; return 1; }
    done
    sed -i '$d' "$_ATQ_LOG" 2>/dev/null   # o nome inválido não conta como cenário executado
}

AC_013_1_ataque_01_sem_certificado_e_bloqueado()          { _exige_bloqueado sem-certificado; }
AC_013_2_ataque_02_ac_falsa_e_bloqueado()                 { _exige_bloqueado ac-falsa; }
AC_013_3_ataque_03_publicar_como_bruno_e_bloqueado()      { _exige_bloqueado publicar-como-bruno; }
AC_014_1_ataque_04_ler_servidor_e_bloqueado()             { _exige_bloqueado ler-servidor; }
AC_014_2_ataque_05_adulterar_e_bloqueado()                { _exige_bloqueado adulterar; }
AC_014_3_ataque_06_redirecionar_e_bloqueado_destinatario_nao_confere() { _exige_bloqueado redirecionar "BLOQUEADO — destinatário não confere"; }
AC_014_4_ataque_07_repetir_e_bloqueado()                  { _exige_bloqueado repetir; }
AC_014_5_ataque_08_falsificar_e_bloqueado()               { _exige_bloqueado falsificar; }
AC_014_6_ataque_09_trocar_chave_e_bloqueado()             { _exige_bloqueado trocar-chave; }

AC_013_4_ataque_10_revogado_sem_revogacao_previa_nao_e_bloqueado() {
    # Controle negativo: com a Eva ainda válida o cenário NÃO pode dar BLOQUEADO (senão ele prova nada).
    _garantir_registro || return 1
    local saida rc
    saida="$(_atacar revogado)"; rc=$?
    [ "$rc" -eq 1 ] || { echo "sem revogação prévia o código deveria ser 1, veio $rc: $saida"; return 1; }
    printf '%s\n' "$saida" | grep -qF "[ataque revogado] FALHOU — NÃO BLOQUEADO — certificado ainda não revogado" \
        || { echo "mensagem inesperada: $saida"; return 1; }
    sed -i '$d' "$_ATQ_LOG" 2>/dev/null   # ainda não é a execução válida do cenário 10
}

AC_013_4_ataque_10_revogado_depois_de_revogar_a_eva_e_bloqueado() {
    _garantir_registro || return 1
    local rc=0
    scripts/revogar.sh --usuario eva >/dev/null 2>&1 || { echo "scripts/revogar.sh --usuario eva falhou"; return 1; }
    _exige_bloqueado revogado "pela LCR" || rc=1
    # Limpeza: a Eva ganha chaves e certificado novos para os próximos testes (e para repetir o grupo).
    _reregistra eva >/dev/null || { echo "re-registro da eva falhou"; return 1; }
    return $rc
}

_ATQ_ESPERADO="sem-certificado ac-falsa publicar-como-bruno ler-servidor adulterar redirecionar repetir falsificar trocar-chave revogado"

# Execução própria dos 10 cenários, na ordem: usada quando o AC_015_4 roda sozinho (`--so AC_015_4`).
_atq_roda_os_dez() {
    local c
    : > "$_ATQ_LOG"
    for c in sem-certificado ac-falsa publicar-como-bruno ler-servidor adulterar redirecionar repetir falsificar trocar-chave; do
        _exige_bloqueado "$c" || { echo "(cenário $c)"; return 1; }
    done
    scripts/revogar.sh --usuario eva >/dev/null 2>&1 || { echo "scripts/revogar.sh --usuario eva falhou"; return 1; }
    local rc=0
    _exige_bloqueado revogado || { echo "(cenário revogado)"; rc=1; }
    _reregistra eva >/dev/null || { echo "re-registro da eva falhou"; return 1; }
    return $rc
}

AC_015_4_script_executa_os_10_cenarios_da_etapa_7_na_ordem() {
    local feito
    feito="$(grep -v '^$' "$_ATQ_LOG" | tr '\n' ' ' | sed 's/ $//')"
    # Numa execução completa os cenários já rodaram acima; sozinho (ou com filtro parcial), roda os 10 aqui.
    if [ "$feito" != "$_ATQ_ESPERADO" ]; then
        _atq_roda_os_dez || return 1
        feito="$(grep -v '^$' "$_ATQ_LOG" | tr '\n' ' ' | sed 's/ $//')"
    fi
    [ "$feito" = "$_ATQ_ESPERADO" ] || { echo "cenários executados: $feito"; echo "esperados:           $_ATQ_ESPERADO"; return 1; }
}
