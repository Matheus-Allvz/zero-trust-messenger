#!/usr/bin/env bash
# Revoga certificados emitidos pela intermediária e publica uma nova LCR.
# Uso: revogar.sh <serial>          revoga o certificado com esse número de série (hex; aceita 0x, ":" e minúsculas)
#      revogar.sh --usuario <id>    revoga TODOS os certificados válidos do usuário (CN = id)
# Marca "R" (keyCompromise) no index.txt da intermediária e chama gerar_lcr.sh (que remonta crl.pem).
# Códigos: 0 ok; 1 uso ou ambiente; 3 serial/usuário não encontrado ou já revogado.
# O reload do nginx no proxy é feito por scripts/revogar.sh (no hospedeiro): a AC não alcança o proxy.
# Só usa a chave da intermediária; a chave da raiz não é tocada (AC-002.6).
source "$(dirname "${BASH_SOURCE[0]}")/_comum.sh"
exigir_senha SENHA_INTERMEDIARIA

uso() { echo "uso: revogar.sh <serial> | --usuario <id>" >&2; exit 1; }
I="$PKI_DIR/inter"
INDEX="$I/index.txt"
[ -s "$I/inter.crt" ] || { echo "erro: a AC Intermediária ainda não existe." >&2; exit 1; }

# Normaliza o serial: tira 0x e ":", passa para maiúsculas, completa com zero à esquerda (tamanho par).
normalizar() {
    local s="${1#0x}"; s="${s#0X}"; s="${s//:/}"; s="${s^^}"
    [[ "$s" =~ ^[0-9A-F]+$ ]] || { echo "erro: serial '$1' não é hexadecimal." >&2; exit 3; }
    [ $(( ${#s} % 2 )) -eq 0 ] || s="0$s"
    echo "$s"
}

# Linha do index.txt do serial: "<status>\t<expira>\t<revogação>\t<serial>\t<arquivo>\t<DN>".
linha_do_serial() { awk -F'\t' -v s="$1" '$4 == s {print; exit}' "$INDEX"; }

revogar_serial() {
    local serial="$1" linha status
    linha="$(linha_do_serial "$serial")"
    [ -n "$linha" ] || { echo "erro: serial $serial não consta em index.txt (nenhum certificado emitido com esse número)." >&2; exit 3; }
    status="${linha%%$'\t'*}"
    [ "$status" = "V" ] || { echo "erro: o certificado $serial já está revogado ou expirado (status $status)." >&2; exit 3; }
    [ -s "$I/emitidos/$serial.pem" ] || { echo "erro: falta a cópia emitidos/$serial.pem." >&2; exit 1; }
    openssl ca -config "$CNF_DIR/intermediaria.cnf" -revoke "$I/emitidos/$serial.pem" \
        -crl_reason keyCompromise -passin env:SENHA_INTERMEDIARIA > /dev/null 2>&1 \
        || { echo "erro: falha ao revogar $serial." >&2; exit 1; }
    echo "revogado: serial $serial (keyCompromise)." >&2
}

[ $# -ge 1 ] || uso
case "$1" in
    --usuario)
        [ $# -eq 2 ] || uso
        ID="$2"
        SERIAIS="$(awk -F'\t' -v cn="CN=$ID" '$1 == "V" { n = split($6, p, "/"); if (p[n] == cn) print $4 }' "$INDEX")"
        [ -n "$SERIAIS" ] || { echo "erro: nenhum certificado válido do usuário '$ID' em index.txt." >&2; exit 3; }
        for s in $SERIAIS; do revogar_serial "$s"; done ;;
    -*) uso ;;
    *)
        [ $# -eq 1 ] || uso
        revogar_serial "$(normalizar "$1")" ;;
esac

"$(dirname "${BASH_SOURCE[0]}")/gerar_lcr.sh"
