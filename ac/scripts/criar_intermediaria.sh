#!/usr/bin/env bash
# AC Intermediária: chave ECDSA P-256 cifrada (AES-256), CSR, emissão pela raiz (CA:TRUE, pathlen:0, 1825 dias).
# Este script e criar_raiz.sh são os ÚNICOS que usam a chave da raiz (AC-002.6): aqui ela assina a
# intermediária e a LCR da raiz, uma única vez; depois disso nenhum script rotineiro a usa.
# Senhas em SENHA_RAIZ e SENHA_INTERMEDIARIA (ambiente). Pode rodar mais de uma vez: se a intermediária
# já existe, não a regera nem toca a chave da raiz; só confere a cadeia e remonta os arquivos públicos.
source "$(dirname "${BASH_SOURCE[0]}")/_comum.sh"
exigir_senha SENHA_INTERMEDIARIA

R="$PKI_DIR/raiz"
I="$PKI_DIR/inter"
[ -s "$R/raiz.crt" ] || { echo "erro: a AC Raiz ainda não existe; rode criar_raiz.sh antes." >&2; exit 1; }
preparar_ac "$I"
umask 077

if [ -s "$I/inter.key" ] && [ -s "$I/inter.crt" ]; then
    echo "AC Intermediária já existe em $I; só conferindo a cadeia e os arquivos públicos."
else
    exigir_senha SENHA_RAIZ
    # Chave P-256 da intermediária, protegida por senha.
    openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 \
        -aes256 -pass env:SENHA_INTERMEDIARIA -out "$I/inter.key"

    # CSR da intermediária.
    openssl req -new -config "$CNF_DIR/intermediaria.cnf" \
        -key "$I/inter.key" -passin env:SENHA_INTERMEDIARIA \
        -subj "/C=BR/O=$ORG/CN=AC Intermediaria Mensageiro" \
        -out "$I/inter.csr"

    # Emissão pela raiz: CA:TRUE, pathlen:0, 1825 dias (única vez que a raiz assina um certificado).
    openssl ca -batch -notext -config "$CNF_DIR/raiz.cnf" -extensions v3_ac_inter \
        -days 1825 -passin env:SENHA_RAIZ \
        -in "$I/inter.csr" -out "$I/inter.crt"

    # LCR da raiz: gerada uma única vez (vazia, 3650 dias), no mesmo ato.
    openssl ca -gencrl -config "$CNF_DIR/raiz.cnf" -crldays 3650 \
        -passin env:SENHA_RAIZ -out "$R/raiz.crl"

    # Primeira LCR da intermediária (30 dias). As renovações ficam com gerar_lcr.sh.
    openssl ca -gencrl -config "$CNF_DIR/intermediaria.cnf" -crldays 30 \
        -passin env:SENHA_INTERMEDIARIA -out "$I/inter.crl"
    echo "AC Intermediária criada em $I."
fi

# Material público em pki_publico (só certificados e LCRs; nenhuma chave).
mkdir -p "$PKI_PUBLICO"
cp "$R/raiz.crt" "$PKI_PUBLICO/raiz.pem"
cp "$I/inter.crt" "$PKI_PUBLICO/intermediaria.pem"
cat "$PKI_PUBLICO/raiz.pem" "$PKI_PUBLICO/intermediaria.pem" > "$PKI_PUBLICO/acs-confiaveis.pem"
# crl.pem = LCR da raiz + LCR da intermediária, gravado de forma atômica.
cat "$R/raiz.crl" "$I/inter.crl" > "$PKI_PUBLICO/crl.pem.tmp"
mv -f "$PKI_PUBLICO/crl.pem.tmp" "$PKI_PUBLICO/crl.pem"
chmod 644 "$PKI_PUBLICO/raiz.pem" "$PKI_PUBLICO/intermediaria.pem" "$PKI_PUBLICO/acs-confiaveis.pem" "$PKI_PUBLICO/crl.pem"

# Verificação da cadeia e das LCRs.
openssl verify -CAfile "$PKI_PUBLICO/raiz.pem" "$PKI_PUBLICO/intermediaria.pem"
openssl crl -in "$R/raiz.crl" -CAfile "$PKI_PUBLICO/raiz.pem" -noout -issuer -nextupdate
openssl crl -in "$I/inter.crl" -CAfile "$PKI_PUBLICO/intermediaria.pem" -noout -issuer -nextupdate
openssl x509 -in "$PKI_PUBLICO/intermediaria.pem" -noout -subject -issuer -dates -ext basicConstraints,keyUsage
