#!/usr/bin/env bash
# Leva o CSR do servidor (gerado pelo proxy) à AC e devolve o fullchain.pem (servidor + intermediária)
# ao volume do proxy. Roda no hospedeiro, na raiz do repositório. Sem arquivo comum entre os contêineres:
# tudo por `docker compose exec -T` e pipe (ADR-005). Senhas ficam no ambiente dos contêineres; nenhuma
# vai na linha de comando.
# Uso: scripts/emitir_servidor.sh
# Variável opcional: ESPERA_CSR (segundos esperando o proxy gerar servidor.csr; padrão 60).
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1   # Git Bash no Windows: não converter /ac/... em caminho do Windows

CSR=/proxy/dados/servidor.csr
FULLCHAIN=/proxy/dados/fullchain.pem
ESPERA="${ESPERA_CSR:-60}"

echo "+ esperando o CSR do proxy ($CSR), até ${ESPERA}s" >&2
t=0
until docker compose exec -T proxy test -s "$CSR" 2>/dev/null; do
    if [ "$t" -ge "$ESPERA" ]; then
        echo "erro: o proxy não gerou $CSR em ${ESPERA}s (o serviço proxy está em execução?)." >&2
        exit 1
    fi
    sleep 2; t=$((t + 2))
done

echo "+ docker compose exec -T proxy cat $CSR | docker compose exec -T ac /ac/scripts/emitir.sh servidor mensageiro.lab" >&2
CERT="$(docker compose exec -T proxy cat "$CSR" | docker compose exec -T ac /ac/scripts/emitir.sh servidor mensageiro.lab)"
[ -n "$CERT" ] || { echo "erro: a AC não devolveu o certificado do servidor." >&2; exit 1; }
INTER="$(docker compose exec -T ac cat /pki/intermediaria.pem)"
[ -n "$INTER" ] || { echo "erro: a AC não tem intermediaria.pem em pki_publico." >&2; exit 1; }

# Grava de forma atômica no volume do proxy (servidor primeiro, intermediária depois) e confere a cadeia.
printf '%s\n%s\n' "$CERT" "$INTER" | docker compose exec -T proxy sh -c \
    "cat > $FULLCHAIN.tmp && mv -f $FULLCHAIN.tmp $FULLCHAIN"
docker compose exec -T proxy openssl verify -CAfile /pki/raiz.pem -untrusted /pki/intermediaria.pem "$FULLCHAIN" >&2 \
    || { echo "erro: o fullchain.pem gravado não fecha a cadeia até a raiz." >&2; exit 1; }
echo "fullchain.pem entregue ao proxy ($FULLCHAIN)." >&2
