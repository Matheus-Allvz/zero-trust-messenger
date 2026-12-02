# Conferência antes de tornar o repositório público (T-024)

Resultado: **nada encontrado**. A árvore e o histórico das 12 branches do GitHub e os PRs #1 a #9
não têm chave privada, senha, token, matrícula, `.env`, volume, certificado, LCR, o PDF do
enunciado nem item de "Outras Atividades". Também não têm coautoria nem nenhum termo da regra
definitiva (veja abaixo). Nenhum valor de segredo aparece neste documento: os comandos imprimem só
contagens.

- **Data:** 2026-12-02. **Base conferida:** `origin/docs/readme-video` em `28a7ca2`, depois de
  `git fetch origin`.
- **Escopo:** 12 refs remotas (`main`, `docs/planejamento`, `docs/readme-video`, `etapa-1-docker`
  a `etapa-8-testes` e `fix/primeira-subida`), que somam **59 commits públicos**. Foram conferidas
  também todas as refs locais (116 commits), incluindo `refs/aracne/checkpoints/*`.
- **Termos da regra definitiva:** lista de termos da regra definitiva, mantida fora do repositório
  (no hook local `.git/hooks/commit-msg`). Os comandos abaixo leem o padrão desse hook.

## Preparação (variáveis usadas nos comandos)

```bash
export MSYS_NO_PATHCONV=1                     # Git Bash no Windows: não converter "ref:caminho"
git fetch origin
RREFS=$(git for-each-ref --format='%(refname)' refs/remotes/origin | grep -v '/HEAD$')
PUB=$(git rev-list $RREFS)                    # commits públicos (59)
ALL=$(git rev-list --all)                     # todas as refs, inclusive as locais da Aracne (116)
# padrão da regra definitiva, lido do hook local (fora do repositório)
HOOK="$(git rev-parse --git-common-dir)/hooks/commit-msg"
PROIB="$(grep -oE "grep -qiE '[^']+'" "$HOOK" | sed -E "s/^grep -qiE '//; s/'\$//")"
NOMES='(\.(key|pem|crt|csr|crl|der|p12|pfx|srl|enc)$)|(^|/)\.env($|\.)|(^|/)volumes?/|\.pdf$|Outras Atividades|(^|/)(index\.txt|serial|crlnumber)(\.old|\.attr)?$'
```

## Verificações e resultados

| # | O que | Comando | Resultado |
|---|---|---|---|
| R01 | Arquivo proibido no histórico público (chave, certificado, CSR, LCR, `.enc`, `.env`, volume, PDF, "Outras Atividades", base da AC) | `git rev-list --objects $RREFS \| cut -d' ' -f2- \| sort -u \| grep -E "$NOMES" \| grep -vx .env.exemplo` | 0 |
| R02 | O mesmo, em todas as refs | `git rev-list --objects --all \| …` (igual ao R01) | 0 |
| R03 | `.env.exemplo` com valor em alguma versão | `git log --all -p --format= -- '*exemplo' \| grep -E '^\+[A-Z_]+=.+'` | 0 linhas |
| R04 | Bloco de chave privada real (cabeçalho `BEGIN … PRIVATE KEY` seguido de Base64) | `git grep -I -h -A1 -E -- '-----BEGIN [A-Z ]*PRIVATE KEY-----$' $ALL -- \| grep -cE '^[A-Za-z0-9+/]{40,}={0,2}$'` | 0 |
| R05 | Certificado, LCR ou CSR em PEM com conteúdo | igual ao R04, com `BEGIN (CERTIFICATE\|X509 CRL\|CERTIFICATE REQUEST)` | 0 |
| R06 | Hex de 64 caracteres (formato do `PROXY_TOKEN`) | `git grep -I -h -o -E '\b[0-9a-f]{64}\b' $ALL -- \| sort -u` | 0 |
| R07 | Valor literal atribuído a `SENHA*`, `PROXY_TOKEN`, `MATRICULA` ou `password` | `git grep -I -h -E '(SENHA[A-Z_]*\|PROXY_TOKEN\|MATRICULA\|PASSWORD\|password)\s*[:=]\s*["'"'"']?[A-Za-z0-9+/_-]{6,}' $ALL --` | só marcadores de teste (ver nota 1) |
| R08 | Valores reais de segredo (`SENHA_*` e `PROXY_TOKEN` de cada `.env` local das worktrees) | para cada valor: `git grep -I -l -F "$valor" $ALL -- \| wc -l` | 42 valores de 6 arquivos: 0 ocorrências |
| R09 | Matrícula real (6 caracteres, lida do `.env` local onde ela está definida e nunca impressa) | `git grep -I -l -F "$M" $ALL -- \| wc -l`; `git rev-list --objects --all \| grep -cF "$M"`; `git log --all --format='%an %ae %cn %ce %B' \| grep -cF "$M"` | 0, 0 e 0 |
| R10 | Material de apoio (os 5 arquivos de "Outras Atividades" e o PDF do enunciado) pelo conteúdo, mesmo com outro nome | para cada arquivo: `git hash-object "$f"` procurado em `git rev-list --objects --all`; e nomes comparados com `find … -printf '%f\n' \| grep -Fxf` | 0 por conteúdo, 0 por nome |
| R11 | Trailer de coautoria em mensagens de commit (o padrão do hook inclui esse trailer) | `git log --all --format=%B \| grep -ciE "$PROIB"` | 0 |
| R12 | Termos proibidos em mensagem, autor ou e-mail | `git log --all --format='%an %ae %cn %ce%n%B' \| grep -ciE "$PROIB"` | 0 |
| R13 | Termos proibidos em nomes de arquivo, histórico público | `git rev-list --objects $RREFS \| cut -d' ' -f2- \| grep -ciE "$PROIB"` | 0 |
| R14 | Termos proibidos no conteúdo de qualquer versão pública, uma alternativa do padrão por vez | `printf '%s' "$PROIB" \| tr '\|' '\n' \| while read -r t; do git grep -I -l -i -E "$t" $PUB -- \| awk -F: '{print $2}' \| sort -u; done` | 0 nas alternativas de nomes, frase, e-mail e emoji; a do trailer de coautoria aparece só em texto que descreve a regra (ver nota 5) |
| R15 | PRs #1 a #9: título, corpo, comentários e revisões | `gh pr list --state all`; para cada n: `gh pr view $n --json title,body,comments,reviews`, buscando `$PROIB` (inclui o trailer de coautoria), `PRIVATE KEY`, `SENHA_X=…`, `PROXY_TOKEN=…` e a matrícula | 9 PRs (todos MERGED): 0 |
| R16 | `git ls-files` com `.env`, `volumes/`, `.key`, `.pem`, `.pdf` ou "Outras Atividades" | `git ls-files \| grep -cE '(^\|/)\.env$\|(^\|/)volumes/\|\.(key\|pem\|pdf)$\|Outras Atividades'` | 0 (nesta worktree e na pasta principal) |
| R17 | `git status` com `.env` ou `volumes/` | `git status --short \| grep -E '\.env$\|volumes/'` | nada (nesta worktree e na pasta principal) |
| R18 | Dockerfiles que copiam segredo, em todas as branches remotas | `git show "$b:$f" \| grep -E '^(COPY\|ADD)'` | só código, scripts, configuração e `requirements.txt` (ver nota 2) |
| R19 | Imagens base | `git show "$b:$f" \| grep '^FROM'` | `python:3.12-slim` (`cliente`, `servidor`), `debian:bookworm-slim` (`ac`), `nginx:1.29-bookworm` (`proxy`) |
| R20 | `requirements.txt` com versões fixas | linhas sem `==` em `cliente/` e `servidor/requirements.txt`, em todas as branches remotas | 0. Valores: `cryptography==50.0.2`, `requests==2.34.2`, `pytest==9.2.0`, `flask==3.1.3`, `gunicorn==27.0.1` |
| R21 | `.gitignore` cobre os gerados | `git check-ignore -q -- <caminho>` para `.env`, `volumes/x`, `a.key`, `b.pem`, `c.crt`, `d.csr`, `e.crl`, `f.srl`, `Outras Atividades/x`, `x.pdf` | todos ignorados; `.env.exemplo` versionado de propósito |
| R22 | `.dockerignore` | `git show origin/main:.dockerignore` | barra `.git`, `.env`, `*.env`, `volumes/`, `*.key`, `*.pem`, `*.csr`, `*.crl`, `*.p12`, `Outras Atividades/`, `.aracne/` |

**Notas**

1. **R07:** só aparecem marcadores de teste e o valor padrão documentado. São eles: `MATRICULA=000000`
   (`ac/scripts/_comum.sh`, `scripts/gerar_env.sh`, `testes/10_pki.sh`); `_E2E_SENHA="senha-de-teste-e2e"`
   (`testes/30_registro.sh`); `_REG_SENHA="senha-de-teste-registro"` (`testes/31_registro_cli.sh`); e
   `-passin pass:senha-errada-de-teste` (`testes/10_pki.sh`, para provar que a senha errada não abre a
   chave). Nenhum é segredo do projeto: os segredos reais vêm de `scripts/gerar_env.sh` (`openssl rand`)
   e ficam só no `.env`, como o R08 confirma.
2. **R18:** `ac` copia `openssl/` e `scripts/`; `proxy`, `nginx.conf.modelo` e `entrypoint.sh`;
   `cliente`, `requirements.txt`, `*.py` e `tests/`; `servidor`, `requirements.txt` e `app.py`. Pelo
   R01, nenhuma dessas pastas tem chave nem certificado em versão alguma.
3. **"PRIVATE KEY" como texto:** a frase aparece em `testes/*.sh`, `cliente/tests/*.py`,
   `docs/visao-geral.md` e na especificação como *assunto da verificação* (por exemplo, o teste que
   confere que a chave da AC começa com `ENCRYPTED PRIVATE KEY`). O R04 confirma que nenhum desses
   arquivos tem bloco de chave.
4. **Alta entropia:** uma varredura de cadeias com 30+ caracteres (letras e números misturados, ou hex
   de 32+) achou só um hash de commit (`docs/validacao-clone-limpo.md`) e um caminho de código .NET
   (`docs/visao-geral.md`).
5. **Trailer de coautoria citado como regra:** a alternativa do trailer de coautoria aparece, como
   nome da regra e não como trailer, em `CONTRIBUTING.md`, `.aracne/spec/001-mensageiro-seguro/tasks.md`,
   `docs/validacao-clone-limpo.md` e `testes/90_clone_limpo.sh` (este último a usa para verificar as
   mensagens). Nenhum commit tem o trailer (R11 = 0). Este relatório não contém nenhuma alternativa
   do padrão. Se a regra "nenhuma referência" valer também para o nome do trailer, esses 4 arquivos
   precisam de ajuste fora desta tarefa.

## Cuidado ao publicar

- **Refs locais da Aracne:** `refs/aracne/checkpoints/*` (só local, 50 refs) têm versões antigas
  com termos da regra definitiva e com uma pasta de configuração local de ferramenta. São 110
  pares versão/arquivo no total; nenhuma dessas versões está em branch do GitHub (R13 e R14 = 0).
  Por isso vale a regra do `CONTRIBUTING.md`: **nunca** `git push --all` nem `git push --mirror`;
  enviar só a branch da etapa.
- O `.env` com a matrícula real fica fora do Git, numa worktree local; a matrícula não aparece em
  nenhum ponto do repositório (R09).
