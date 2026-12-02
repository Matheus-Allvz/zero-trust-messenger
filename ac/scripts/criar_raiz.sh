#!/usr/bin/env bash
# AC Raiz: chave ECDSA P-384 cifrada (AES-256), certificado autoassinado SHA-384, 10 anos.
# Senha em SENHA_RAIZ e matrícula em MATRICULA (ambiente). Pode rodar mais de uma vez:
# se a raiz já existe, não faz nada (nunca regenera nem sobrescreve a chave).
source "$(dirname "${BASH_SOURCE[0]}")/_comum.sh"
exigir_senha SENHA_RAIZ

R="$PKI_DIR/raiz"
preparar_ac "$R"

if [ -s "$R/raiz.key" ] && [ -s "$R/raiz.crt" ]; then
    echo "AC Raiz já existe em $R; nada a fazer."
else
    umask 077
    # Chave privada da raiz, curva P-384, protegida por senha (PKCS#8 cifrado).
    openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-384 \
        -aes256 -pass env:SENHA_RAIZ -out "$R/raiz.key"

    # Certificado autoassinado, SHA-384, 3650 dias.
    openssl req -new -x509 -config "$CNF_DIR/raiz.cnf" -extensions v3_ac_raiz \
        -key "$R/raiz.key" -passin env:SENHA_RAIZ -sha384 -days 3650 \
        -subj "/C=BR/O=$ORG/CN=AC Raiz Mensageiro $MATRICULA" \
        -out "$R/raiz.crt"
    chmod 600 "$R/raiz.key"
    echo "AC Raiz criada em $R."
fi

openssl x509 -in "$R/raiz.crt" -noout -subject -issuer -dates -ext basicConstraints,keyUsage
