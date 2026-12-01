#!/usr/bin/env bash
# Renova a LCR da intermediária (30 dias), remonta crl.pem e faz o proxy recarregar a LCR.
# Roda no hospedeiro, na raiz do repositório. Uso: scripts/gerar_lcr.sh
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1   # Git Bash no Windows: não converter /ac/... em caminho do Windows

echo "+ docker compose exec -T ac /ac/scripts/gerar_lcr.sh" >&2
docker compose exec -T ac /ac/scripts/gerar_lcr.sh

if docker compose exec -T proxy sh -c '[ -s /run/nginx.pid ] && kill -0 "$(cat /run/nginx.pid)"' >/dev/null 2>&1; then
    echo "+ docker compose exec -T proxy nginx -s reload" >&2
    docker compose exec -T proxy nginx -s reload \
        || { echo "erro: o nginx está ativo, mas o reload falhou." >&2; exit 1; }
    echo "proxy recarregado com a nova LCR." >&2
else
    echo "aviso: o nginx do proxy não está em execução; ele lerá a nova LCR ao iniciar." >&2
fi
