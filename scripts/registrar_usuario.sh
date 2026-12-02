#!/usr/bin/env bash
# Registra um usuário ponta a ponta, imprimindo cada comando executado (para aparecer no vídeo):
#   1. mensageiro.py registrar <id>            (no cliente: gera as três chaves, grava o arquivo cifrado e o CSR)
#   2. CSR -> emitir_usuario.sh -> certificado (só o CSR vai à AC; a chave privada fica no cliente)
#   3. mensageiro.py instalar-certificado <id> (no cliente: confere o certificado e a cadeia)
#   4. mensageiro.py publicar <id>             (no cliente: monta, assina e publica o pacote)
# A senha é pedida uma vez (ou vem de MENSAGEIRO_SENHA) e propagada por variável de ambiente:
# nunca aparece na linha de comando. Roda no hospedeiro, na raiz do repositório.
# Uso: scripts/registrar_usuario.sh <id>
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1   # Git Bash no Windows: não converter /dados/... em caminho do Windows

[ $# -eq 1 ] || { echo "uso: scripts/registrar_usuario.sh <id>   (ex.: alice, bruno, eva)" >&2; exit 1; }
ID="$1"
[[ "$ID" =~ ^[a-z][a-z0-9_-]{1,31}$ ]] || { echo "erro: id inválido (minúsculas, números, '-' ou '_', 2 a 32 caracteres)" >&2; exit 1; }

if [ -z "${MENSAGEIRO_SENHA:-}" ]; then
    read -rsp "Senha de $ID: " MENSAGEIRO_SENHA; echo >&2
    read -rsp "Repita a senha: " CONFIRMA; echo >&2
    [ "$MENSAGEIRO_SENHA" = "$CONFIRMA" ] || { echo "erro: as senhas não conferem" >&2; exit 1; }
    unset CONFIRMA
fi
[ -n "$MENSAGEIRO_SENHA" ] || { echo "erro: a senha não pode ser vazia" >&2; exit 1; }
export MENSAGEIRO_SENHA

CLI=(docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py)

echo "+ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py registrar $ID" >&2
"${CLI[@]}" registrar "$ID"

echo "+ docker compose exec -T cliente cat /dados/$ID/csr.pem | scripts/emitir_usuario.sh $ID | docker compose exec -T cliente python mensageiro.py instalar-certificado $ID" >&2
docker compose exec -T cliente cat "/dados/$ID/csr.pem" \
    | scripts/emitir_usuario.sh "$ID" "$ID@cerradosaude.lab" \
    | docker compose exec -T cliente python mensageiro.py instalar-certificado "$ID"

echo "+ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py publicar $ID" >&2
"${CLI[@]}" publicar "$ID"
