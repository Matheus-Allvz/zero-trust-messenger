#!/usr/bin/env bash
# Renova SÓ a LCR da intermediária (30 dias) e remonta crl.pem (LCR da raiz + LCR da intermediária)
# de forma atômica em pki_publico. Não usa a chave nem a senha da raiz: a LCR da raiz foi criada
# uma única vez por criar_intermediaria.sh e aqui só é copiada (AC-002.6).
source "$(dirname "${BASH_SOURCE[0]}")/_comum.sh"
exigir_senha SENHA_INTERMEDIARIA

I="$PKI_DIR/inter"
LCR_RAIZ="$PKI_DIR/raiz/raiz.crl"
[ -s "$I/inter.crt" ] && [ -s "$LCR_RAIZ" ] \
    || { echo "erro: a AC ainda não foi criada (faltam a intermediária ou a LCR da raiz)." >&2; exit 1; }

openssl ca -gencrl -config "$CNF_DIR/intermediaria.cnf" -crldays 30 \
    -passin env:SENHA_INTERMEDIARIA -out "$I/inter.crl" > /dev/null 2>&1 \
    || { echo "erro: falha ao gerar a LCR da intermediária." >&2; exit 1; }

mkdir -p "$PKI_PUBLICO"
cat "$LCR_RAIZ" "$I/inter.crl" > "$PKI_PUBLICO/crl.pem.tmp"
chmod 644 "$PKI_PUBLICO/crl.pem.tmp"
mv -f "$PKI_PUBLICO/crl.pem.tmp" "$PKI_PUBLICO/crl.pem"
echo "crl.pem atualizado (LCR da raiz + LCR da intermediária)." >&2
