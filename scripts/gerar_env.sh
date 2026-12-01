#!/usr/bin/env bash
# Gera o arquivo .env com segredos aleatórios (openssl rand). Não sobrescreve um .env existente.
# Uso: scripts/gerar_env.sh [agente]
#   sem argumento: padrões oficiais (rede "mensageiro", projeto padrão do compose, porta 8443);
#   com o nome de um agente (ex.: zt-plutao): rede mensageiro-<agente>, projeto <agente> e a porta dele
#   (regras de Git, "uma worktree por agente"): zt-plutao 8444, zt-netuno 8445, zt-marte 8446,
#   zt-mercurio 8447, zt-cometa 8448, zt-orion 8449.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -e .env ]; then echo ".env já existe; nada feito." >&2; exit 1; fi

AGENTE="${1:-}"
REDE=""; PROJETO=""; PORTA=""
if [ -n "$AGENTE" ]; then
  case "$AGENTE" in
    zt-plutao)   PORTA=8444 ;;
    zt-netuno)   PORTA=8445 ;;
    zt-marte)    PORTA=8446 ;;
    zt-mercurio) PORTA=8447 ;;
    zt-cometa)   PORTA=8448 ;;
    zt-orion)    PORTA=8449 ;;
    *) echo "erro: agente '$AGENTE' desconhecido (use zt-plutao, zt-netuno, zt-marte, zt-mercurio, zt-cometa ou zt-orion; sem argumento = padrões oficiais)." >&2; exit 1 ;;
  esac
  REDE="mensageiro-${AGENTE#zt-}"
  PROJETO="$AGENTE"
fi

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
  echo "REDE_MENSAGEIRO=$REDE"
  echo "COMPOSE_PROJECT_NAME=$PROJETO"
  echo "PORTA_PROXY=$PORTA"
} > .env
echo ".env criado (fora do Git)${AGENTE:+ para $AGENTE: rede mensageiro-${AGENTE#zt-}, projeto $AGENTE, porta ${PORTA}}."
