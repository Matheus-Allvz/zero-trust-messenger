#!/usr/bin/env bash
# Gera o arquivo .env com segredos aleatórios (openssl rand). Não sobrescreve um .env existente.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -e .env ]; then echo ".env já existe; nada feito." >&2; exit 1; fi
if [ -z "${MATRICULA:-}" ]; then
  MATRICULA=000000
  echo "[PREMISSA] MATRICULA não informada: usando 000000. Rode 'MATRICULA=<sua> $0' para usar a sua." >&2
fi
umask 077
seg() { openssl rand -base64 24 | tr -d '/+=\n'; }
{
  echo "MATRICULA=$MATRICULA"
  echo "SENHA_RAIZ=$(seg)"
  echo "SENHA_INTERMEDIARIA=$(seg)"
  echo "SENHA_CHAVE_SERVIDOR=$(seg)"
  echo "PROXY_TOKEN=$(openssl rand -hex 32)"
  echo "SENHA_ALICE=$(seg)"
  echo "SENHA_BRUNO=$(seg)"
  echo "SENHA_EVA=$(seg)"
} > .env
echo ".env criado (fora do Git)."
