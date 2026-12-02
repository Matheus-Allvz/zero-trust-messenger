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

# Comparações feitas DENTRO do proxy, onde estão a chave (cifrada) e a senha (ambiente do contêiner).
PUB_CHAVE='openssl pkey -in /proxy/dados/servidor.key -passin env:SENHA_CHAVE_SERVIDOR -pubout 2>/dev/null | sha256sum'
csr_bate_com_a_chave() {
    docker compose exec -T proxy sh -c "[ \"\$(openssl req -in $CSR -noout -pubkey 2>/dev/null | sha256sum)\" = \"\$($PUB_CHAVE)\" ]" 2>/dev/null
}
cert_bate_com_a_chave() {
    docker compose exec -T proxy sh -c "[ \"\$(openssl x509 -in $FULLCHAIN -noout -pubkey 2>/dev/null | sha256sum)\" = \"\$($PUB_CHAVE)\" ]" 2>/dev/null
}

# Corrida da primeira subida: o proxy pode refazer chave e CSR (reinício, volume limpo) entre a leitura do CSR
# e a gravação do certificado. Por isso confere antes e depois, e tenta de novo se o par não bater.
for tentativa in 1 2 3; do
    # O CSR tem de ser da chave que o proxy tem agora (ele mesmo refaz o CSR se não for, em até 2 s).
    t=0
    until csr_bate_com_a_chave; do
        [ "$t" -lt 20 ] || { echo "erro: o CSR do proxy não corresponde à chave dele (o proxy está reiniciando?)." >&2; exit 1; }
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

    # O certificado entregue tem de ser da chave atual do proxy.
    if cert_bate_com_a_chave; then
        echo "fullchain.pem entregue ao proxy ($FULLCHAIN)." >&2
        exit 0
    fi
    echo "aviso: o certificado emitido não bate com a chave atual do proxy (tentativa $tentativa de 3); descartando e emitindo de novo." >&2
    docker compose exec -T proxy rm -f "$FULLCHAIN" >&2 || true
    sleep 2
done
echo "erro: não consegui entregar um fullchain.pem que bata com a chave do proxy em 3 tentativas." >&2
exit 1
