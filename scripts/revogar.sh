#!/usr/bin/env bash
# Revoga um certificado e faz o proxy recarregar a LCR. Roda no hospedeiro, na raiz do repositório.
# Uso: scripts/revogar.sh <serial> | --usuario <id>
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1   # Git Bash no Windows: não converter /ac/... em caminho do Windows

echo "+ docker compose exec -T ac /ac/scripts/revogar.sh $*" >&2
docker compose exec -T ac /ac/scripts/revogar.sh "$@"

# O nginx só lê a LCR na partida ou no reload: sem o reload, o certificado revogado continuaria aceito.
if docker compose exec -T proxy sh -c '[ -s /run/nginx.pid ] && kill -0 "$(cat /run/nginx.pid)"' >/dev/null 2>&1; then
    echo "+ docker compose exec -T proxy nginx -s reload" >&2
    docker compose exec -T proxy nginx -s reload \
        || { echo "erro: o nginx está ativo, mas o reload falhou; o certificado revogado ainda pode ser aceito." >&2; exit 1; }
    echo "proxy recarregado com a nova LCR." >&2
else
    echo "aviso: o nginx do proxy não está em execução; ele lerá a nova LCR ao iniciar." >&2
fi
