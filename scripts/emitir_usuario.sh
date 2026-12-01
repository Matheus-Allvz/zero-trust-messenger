#!/usr/bin/env bash
# Emite o certificado de um usuário: lê o CSR do stdin, passa à AC por pipe e imprime o certificado PEM
# no stdout (mensagens em stderr). Só o CSR vai para a AC; a chave privada nasce e fica no contêiner
# cliente (AC-003.8). Roda no hospedeiro, na raiz do repositório.
# Uso: scripts/emitir_usuario.sh <id> [email]
# Exemplo de encadeamento (feito por registrar_usuario.sh):
#   docker compose exec -T cliente <comando que imprime o CSR> | scripts/emitir_usuario.sh alice \
#     | docker compose exec -T cliente <comando que instala o certificado>
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1   # Git Bash no Windows: não converter /ac/... em caminho do Windows

[ $# -ge 1 ] && [ $# -le 2 ] || { echo "uso: scripts/emitir_usuario.sh <id> [email]  (CSR no stdin; certificado no stdout)" >&2; exit 1; }

echo "+ docker compose exec -T ac /ac/scripts/emitir.sh usuario $*" >&2
docker compose exec -T ac /ac/scripts/emitir.sh usuario "$@"
