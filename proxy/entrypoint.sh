#!/usr/bin/env bash
# Partida do proxy (nginx). O contêiner fica de pé desde o início e só inicia o nginx quando tudo existe
# e está coerente:
#  1. espera os segredos do ambiente (senha da chave do servidor e token do proxy);
#  2. na primeira partida, gera a chave P-256 do servidor CIFRADA (AES-256) e o CSR (CN=mensageiro.lab);
#  3. espera o fullchain.pem (emitido pela AC por scripts/emitir_servidor.sh), a LCR e as ACs confiáveis,
#     e só aceita um fullchain.pem cuja chave pública seja a da chave deste proxy;
#  4. grava a senha da chave e a configuração final (com o token) na tmpfs /dev/shm, nunca no volume;
#  5. inicia o nginx em primeiro plano.
# Coerência (corrida da primeira subida): chave, CSR e fullchain precisam ser do mesmo par. Um CSR que não
# bata com a chave é refeito; um fullchain que não bata com a chave é descartado e uma nova emissão é pedida
# (o CSR certo fica no volume, esperando scripts/emitir_servidor.sh).
set -euo pipefail

DADOS=/proxy/dados
PKI=/pki
TMPFS=/dev/shm/proxy
CHAVE="$DADOS/servidor.key"
CSR="$DADOS/servidor.csr"
FULLCHAIN="$DADOS/fullchain.pem"

log() { echo "[proxy] $*" >&2; }

# Como PID 1, o bash ignora SIGTERM por padrão; sem isto o `docker compose restart` esperava 10 s e
# matava o processo no meio de uma geração de chave. Com o trap, ele sai limpo (o nginx, depois do exec,
# trata o sinal sozinho).
trap 'exit 0' TERM INT

# Chaves públicas (em PEM) da chave privada, do CSR e do primeiro certificado do fullchain.
pub_chave() { openssl pkey -in "$CHAVE" -passin env:SENHA_CHAVE_SERVIDOR -pubout 2>/dev/null; }
pub_csr()   { openssl req -in "$CSR" -noout -pubkey 2>/dev/null; }
pub_cert()  { openssl x509 -in "$FULLCHAIN" -noout -pubkey 2>/dev/null; }

gerar_csr() {
    local tmp="$CSR.tmp.$$"
    openssl req -new -key "$CHAVE" -passin env:SENHA_CHAVE_SERVIDOR \
        -subj "/C=BR/O=Rede Cerrado Saude/CN=mensageiro.lab" -out "$tmp"
    mv -f "$tmp" "$CSR"   # troca atômica: quem lê o CSR nunca vê um arquivo pela metade
}

# 1. Segredos (o contêiner espera em vez de falhar: o ambiente pode chegar depois do arquivo de variáveis).
esperou=0
while [ -z "${SENHA_CHAVE_SERVIDOR:-}" ] || [ -z "${PROXY_TOKEN:-}" ]; do
    [ "$esperou" -eq 0 ] && log "aguardando SENHA_CHAVE_SERVIDOR e PROXY_TOKEN (rode scripts/gerar_env.sh e docker compose up -d)."
    esperou=1; sleep 5
done
case "$PROXY_TOKEN" in *[!A-Za-z0-9._-]*) log "erro: PROXY_TOKEN só pode ter letras, números, ponto, hífen e sublinhado."; exit 1 ;; esac

# 2. Chave cifrada e CSR do servidor.
mkdir -p "$DADOS"
umask 077

# Garante chave e CSR coerentes. Roda na partida e a cada volta da espera: se o volume for limpo enquanto o
# proxy espera (inicializar_pki.sh --recriar), a chave é refeita em vez de o contêiner sair.
garantir_chave_e_csr() {
    if [ ! -s "$CHAVE" ]; then
        log "gerando a chave P-256 do servidor (cifrada com senha)."
        openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 \
            -aes256 -pass env:SENHA_CHAVE_SERVIDOR -out "$CHAVE.tmp.$$"
        mv -f "$CHAVE.tmp.$$" "$CHAVE"   # a chave só aparece inteira
        rm -f "$CSR" "$FULLCHAIN"        # chave nova: o CSR e o certificado antigos não valem
    fi
    if [ -z "$(pub_chave)" ]; then
        log "erro: não consegui abrir $CHAVE com SENHA_CHAVE_SERVIDOR (senha diferente da usada ao gerar a chave?). Apague o volume proxy_dados ou use scripts/inicializar_pki.sh --recriar."
        exit 1
    fi
    # O CSR tem de ser da chave atual; se faltar ou for de outra chave, refaz.
    if [ ! -s "$CSR" ] || [ "$(pub_csr)" != "$(pub_chave)" ]; then
        log "gerando o CSR do servidor (CN=mensageiro.lab) para a chave atual."
        gerar_csr
    fi
}

# 3. Espera o certificado emitido e o material público da AC; descarta o que não for deste par de chaves.
avisou_espera=0
while :; do
    garantir_chave_e_csr
    # Um fullchain de outra chave (corrida na primeira subida, volume antigo) nunca é aceito.
    if [ -s "$FULLCHAIN" ] && [ "$(pub_cert)" != "$(pub_chave)" ]; then
        log "o fullchain.pem não corresponde à chave deste proxy: descartado. Nova emissão necessária (scripts/emitir_servidor.sh)."
        rm -f "$FULLCHAIN"
        avisou_espera=0
    fi
    if [ -s "$FULLCHAIN" ] && [ -s "$PKI/crl.pem" ] && [ -s "$PKI/acs-confiaveis.pem" ]; then
        break
    fi
    [ "$avisou_espera" -eq 0 ] && log "aguardando fullchain.pem (da chave atual), crl.pem e acs-confiaveis.pem (rode scripts/inicializar_pki.sh)."
    avisou_espera=1; sleep 2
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
