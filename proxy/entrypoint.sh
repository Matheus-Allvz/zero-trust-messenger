#!/usr/bin/env bash
# Partida do proxy (nginx). O contêiner fica de pé desde o início e só inicia o nginx quando tudo existe.
#  1. espera os segredos do ambiente (senha da chave do servidor e token do proxy);
#  2. na primeira partida, gera a chave P-256 do servidor CIFRADA (AES-256) e o CSR (CN=mensageiro.lab);
#  3. espera o fullchain.pem (emitido pela AC por scripts/emitir_servidor.sh), a LCR e as ACs confiáveis;
#  4. grava a senha da chave e a configuração final (com o token) na tmpfs /dev/shm, nunca no volume;
#  5. inicia o nginx em primeiro plano.
set -euo pipefail

DADOS=/proxy/dados
PKI=/pki
TMPFS=/dev/shm/proxy
CHAVE="$DADOS/servidor.key"
CSR="$DADOS/servidor.csr"
FULLCHAIN="$DADOS/fullchain.pem"

log() { echo "[proxy] $*" >&2; }

# 1. Segredos (o contêiner espera em vez de falhar: o ambiente pode chegar depois do .env).
esperou=0
while [ -z "${SENHA_CHAVE_SERVIDOR:-}" ] || [ -z "${PROXY_TOKEN:-}" ]; do
    [ "$esperou" -eq 0 ] && log "aguardando SENHA_CHAVE_SERVIDOR e PROXY_TOKEN (rode scripts/gerar_env.sh e docker compose up -d)."
    esperou=1; sleep 5
done
case "$PROXY_TOKEN" in *[!A-Za-z0-9._-]*) log "erro: PROXY_TOKEN só pode ter letras, números, ponto, hífen e sublinhado."; exit 1 ;; esac

# 2. Chave cifrada e CSR do servidor.
mkdir -p "$DADOS"
umask 077
if [ ! -s "$CHAVE" ]; then
    log "gerando a chave P-256 do servidor (cifrada com senha)."
    openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 \
        -aes256 -pass env:SENHA_CHAVE_SERVIDOR -out "$CHAVE"
    rm -f "$CSR" "$FULLCHAIN"
fi
if [ ! -s "$CSR" ]; then
    log "gerando o CSR do servidor (CN=mensageiro.lab)."
    openssl req -new -key "$CHAVE" -passin env:SENHA_CHAVE_SERVIDOR \
        -subj "/C=BR/O=Rede Cerrado Saude/CN=mensageiro.lab" -out "$CSR"
fi

# 3. Espera o certificado emitido e o material público da AC.
esperou=0
until [ -s "$FULLCHAIN" ] && [ -s "$PKI/crl.pem" ] && [ -s "$PKI/acs-confiaveis.pem" ]; do
    [ "$esperou" -eq 0 ] && log "aguardando fullchain.pem, crl.pem e acs-confiaveis.pem (rode scripts/inicializar_pki.sh)."
    esperou=1; sleep 2
done

# 4. Senha da chave e configuração final, só na tmpfs.
mkdir -p "$TMPFS"
printf '%s\n' "$SENHA_CHAVE_SERVIDOR" > "$TMPFS/senha_chave"
sed "s|__PROXY_TOKEN__|$PROXY_TOKEN|g" /proxy/nginx.conf.modelo > "$TMPFS/nginx.conf"
ln -sf "$TMPFS/nginx.conf" /etc/nginx/nginx.conf   # para `nginx -s reload` achar a configuração

# 5. nginx em primeiro plano (PID 1), para o `docker compose restart` e o reload funcionarem.
nginx -t >&2
log "iniciando o nginx em 8443 (TLS 1.3, mTLS, LCR)."
exec nginx -g 'daemon off;'
