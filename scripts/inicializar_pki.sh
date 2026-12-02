#!/usr/bin/env bash
# Cria (ou recria do zero) a PKI: raiz, intermediária, LCR e o certificado do servidor do proxy.
# Roda no hospedeiro, na raiz do repositório, com os contêineres no ar (docker compose up -d).
# Uso: scripts/inicializar_pki.sh [--recriar]
#   sem argumento: cria o que falta (criar_raiz e criar_intermediaria são idempotentes).
#   --recriar:     apaga o CONTEÚDO dos volumes da AC, pki_publico, proxy_dados, servidor_dados e dados_*
#                  (por exec nos contêineres; os volumes continuam existindo), recria raiz, intermediária e
#                  LCR, reinicia o proxy (que gera chave e CSR novos) e entrega o fullchain.pem.
# Senhas ficam no ambiente dos contêineres (arquivo de variáveis); nenhuma vai na linha de comando.
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1   # Git Bash no Windows: não converter /ac/... em caminho do Windows

RECRIAR=0
case "${1:-}" in
    "") ;;
    --recriar) RECRIAR=1 ;;
    *) echo "uso: scripts/inicializar_pki.sh [--recriar]" >&2; exit 1 ;;
esac
[ $# -le 1 ] || { echo "uso: scripts/inicializar_pki.sh [--recriar]" >&2; exit 1; }

em_execucao() { [ -n "$(docker compose ps -q --status running "$1" 2>/dev/null)" ]; }
em_execucao ac || { echo "erro: o serviço ac não está em execução (docker compose up -d)." >&2; exit 1; }
docker compose exec -T ac sh -c '[ -n "${SENHA_RAIZ:-}" ] && [ -n "${SENHA_INTERMEDIARIA:-}" ]' \
    || { echo "erro: as senhas da AC estão vazias no serviço ac: rode scripts/gerar_env.sh e depois docker compose up -d." >&2; exit 1; }

# O proxy precisa estar no ar para o volume dele ser limpo e para gerar o CSR; se não estiver, sobe.
if ! em_execucao proxy; then
    echo "== subindo o proxy (docker compose up -d proxy)" >&2
    docker compose up -d proxy > /dev/null 2>&1 || echo "aviso: não consegui subir o proxy." >&2
fi

if [ "$RECRIAR" -eq 1 ]; then
    echo "== apagando o conteúdo dos volumes (a AC será recriada do zero)" >&2
    docker compose exec -T ac sh -c 'find /ac/dados /pki -mindepth 1 -delete'
    for par in "proxy:/proxy/dados" "servidor:/dados"; do
        s="${par%%:*}"; d="${par#*:}"
        if em_execucao "$s"; then docker compose exec -T "$s" sh -c "find $d -mindepth 1 -delete"
        else echo "aviso: serviço $s não está em execução; o volume dele não foi limpo." >&2; fi
    done
    if em_execucao cliente; then
        docker compose exec -T cliente sh -c 'find /dados -mindepth 2 -delete'
    else
        echo "aviso: serviço cliente não está em execução; os volumes dados_* não foram limpos." >&2
    fi
fi

echo "== AC raiz" >&2
docker compose exec -T ac /ac/scripts/criar_raiz.sh > /dev/null
echo "== AC intermediária, LCRs e cadeia" >&2
docker compose exec -T ac /ac/scripts/criar_intermediaria.sh > /dev/null
SERIAL_RAIZ="$(docker compose exec -T ac openssl x509 -in /pki/raiz.pem -noout -serial | tr -d '\r')"
echo "PKI pronta: raiz com $SERIAL_RAIZ" >&2

# O proxy gera chave cifrada e CSR do servidor na primeira partida (T-009); reiniciá-lo após --recriar
# faz ele gerar de novo. Depois, a AC emite e o fullchain.pem volta para o volume dele.
# Só reinicia o proxy depois de --recriar (o nginx pode estar rodando com a chave antiga e precisa refazê-la).
# Sem --recriar o proxy que está esperando o certificado não é tocado: reiniciá-lo no meio da geração da chave
# era uma das janelas da corrida da primeira subida; ele mesmo mantém chave e CSR coerentes.
if em_execucao proxy; then
    if [ "$RECRIAR" -eq 1 ] || ! docker compose exec -T proxy test -s /proxy/dados/fullchain.pem 2>/dev/null; then
        if [ "$RECRIAR" -eq 1 ]; then
            echo "== reiniciando o proxy (chave e CSR novos) e emitindo o certificado do servidor" >&2
            docker compose restart proxy > /dev/null 2>&1
        else
            echo "== emitindo o certificado do servidor" >&2
        fi
        if ESPERA_CSR="${ESPERA_CSR:-30}" scripts/emitir_servidor.sh; then :
        else
            echo "aviso: o certificado do servidor não foi emitido (o proxy ainda não gerou o CSR?). Quando ele gerar, rode scripts/emitir_servidor.sh." >&2
        fi
    fi
else
    echo "aviso: o serviço proxy não está em execução; rode scripts/emitir_servidor.sh depois de subi-lo." >&2
fi
