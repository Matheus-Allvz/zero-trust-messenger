#!/usr/bin/env bash
# Prepara o terminal (Git Bash) para gravar e usar o mensageiro. Use SEMPRE com `source`, na raiz do repositório:
#   source scripts/preparar_terminal.sh
# Faz quatro coisas, nesta janela (por isso precisa ser `source`; com `bash ...` nada fica definido):
#   1. confere que a pasta atual é a do projeto (onde está o docker-compose.yml);
#   2. exporta MSYS_NO_PATHCONV=1 (o Git Bash não converte /pki/... em C:/Program Files/Git/pki/...) e
#      DOCKER_CLI_HINTS=false (o Docker Desktop não mostra dicas como "What's next" no meio da gravação);
#   3. pede a senha, sem eco, e a exporta em MENSAGEIRO_SENHA, MENSAGEIRO_SENHA_ALICE e MENSAGEIRO_SENHA_BRUNO
#      (a mesma para os três usuários; a senha nunca é escrita em arquivo nem na linha de comando);
#   4. define a função `cli` (o mensageiro.py dentro do contêiner `cliente`).
# Não usa `set -e` nem `exit` para não fechar nem alterar a janela de quem a carrega.

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
    echo "erro: este arquivo precisa ser carregado com source, não executado." >&2
    echo "      Na pasta do projeto, rode:  source scripts/preparar_terminal.sh" >&2
    exit 1
fi

_pt_raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ ! -f docker-compose.yml ] || ! [ "$PWD" -ef "$_pt_raiz" ]; then
    echo "erro: você não está na pasta do projeto. Rode primeiro:" >&2
    echo "      cd \"$_pt_raiz\"" >&2
    unset _pt_raiz
    return 1
fi
unset _pt_raiz

export MSYS_NO_PATHCONV=1
export DOCKER_CLI_HINTS=false

read -rsp "Senha para alice, bruno e eva (escolha agora; não aparece na tela): " MENSAGEIRO_SENHA
echo
if [ -z "$MENSAGEIRO_SENHA" ]; then
    unset MENSAGEIRO_SENHA
    echo "erro: a senha não pode ser vazia. Rode de novo: source scripts/preparar_terminal.sh" >&2
    return 1
fi
export MENSAGEIRO_SENHA
export MENSAGEIRO_SENHA_ALICE="$MENSAGEIRO_SENHA"
export MENSAGEIRO_SENHA_BRUNO="$MENSAGEIRO_SENHA"

cli() {
    docker compose exec -T -e MENSAGEIRO_SENHA -e MENSAGEIRO_SENHA_ALICE -e MENSAGEIRO_SENHA_BRUNO \
        cliente python mensageiro.py "$@"
}

echo "Terminal pronto: senha definida, cli disponível, caminhos sem conversão."
