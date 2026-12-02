# Validação final a partir de um clone limpo (T-025)

Data: 2026-12-02. Sem segredo, chave, senha nem matrícula neste arquivo (a matrícula usada na validação é um valor de
teste, não a real; a senha foi uma variável aleatória descartável, mostrada aqui só como `<senha>`).

## Resultado

| Critério (Done when) | Resultado |
|---|---|
| Clone limpo: todos os testes `OK`, total `N/N` | **93/93 testes aprovados**, saída 0, 471 s (7 min 51 s); nenhum `FALHOU` |
| `pytest` do `cliente` | **222 passaram** (`-k AC_015_8`: 63; `-k AC_018_4`: 21) |
| Passos do guia seguidos ao pé da letra | **sim**, blocos 1 a 10 na ordem; divergências listadas abaixo (G1 a G7) |
| Repositório sem chave, senha, `.env`, volume, PDF, material pessoal | **nada encontrado** (ver "Checagens do repositório") |
| Nenhum commit com os termos proibidos nem coautoria | **0 ocorrências** na árvore e no histórico |
| `AC_015_7` | `./testar.sh --so AC_015_7`: **1/1 OK** (clone limpo automatizado, com 93/93 dentro dele) |
| Nenhum passo manual além de gerar o `.env` | **sim**, salvo a digitação da senha do guia (G2) |

**Commit testado:** `6f5bb6b4e18ca0518baed253f8313a0a7bb63edd`, uma integração local (sem push) de três pontas:

| Parte | Commit |
|---|---|
| `origin/main` (Etapas 1 a 8; merge do PR #9) | `b261c09` |
| `origin/docs/readme-video` (README, guia do vídeo, log do ensaio) | `62b203f` |
| T-025: teste `AC_015_7` e o `testar.sh` com `SO_POR_FILTRO` | `9ffc82e` |

Motivo da integração: na data, `docs/readme-video` ainda não estava na `main` e o `AC_015_7` ainda não existia; o guia só
podia ser seguido sobre o conjunto dos três. Quando as branches forem integradas, o conteúdo testado é o mesmo.

## Como foi feito

1. **Teste automatizado `AC_015_7`** (`testes/90_clone_limpo.sh`, só com `--so`): clona o commit atual, confere o histórico e os
   arquivos versionados, gera o `.env` (única ação manual), isola projeto, rede e porta, roda `docker compose up -d --build` e o
   `./testar.sh` inteiro do clone, exige `N/N`, e apaga a segunda pilha e a pasta. Rodado sobre `9ffc82e`: **OK**; sem restos
   (0 contêineres, redes ou volumes do clone).
2. **Validação manual completa**: `git clone` local da integração `6f5bb6b` numa pasta nova (sem `.env`, sem volumes, 8443
   livre, rede `mensageiro` inexistente, ambos conferidos), pilha **oficial** (rede `mensageiro`, porta 8443), seguindo o
   `docs/guia-video.md` bloco a bloco. O `b4_ac.sh` do bloco 4 foi extraído do próprio guia (bloco ```sh), não reescrito.

## Checagens do repositório (no clone)

| Comando | Resultado |
|---|---|
| `git ls-files \| grep -E '(^\|/)\.env$\|\.key$\|\.pem$\|\.pdf$\|^Outras Atividades/\|^volumes/'` | 0 linhas (85 arquivos versionados) |
| `git grep -nE 'BEGIN (EC \|ENCRYPTED \|RSA )?PRIV[A]TE KEY'` (cabeçalho PEM de chave privada, na árvore) | 7 linhas, todas **texto de teste ou documentação** (padrões e `assert` em `test_pacote.py`, `testes/10_pki.sh`, `testes/30_registro.sh`, menções em `tasks.md` e `visao-geral.md`); nenhum bloco de chave |
| `git grep -nE '^[A-Za-z0-9+/]{64}$'` (corpo PEM na árvore) e o mesmo em `git log --all -p` (linhas adicionadas) | 0 e 0 |
| `git log --all -p -S"PRIV""ATE KEY"` (mesma busca, no histórico) | só as mesmas linhas de teste e documentação |
| Termos proibidos: `git grep -il` na árvore; mensagens, autor e e-mail em `git log --all`; `git log -S` por termo | 0, 0 e 0; sem trailer de coautoria |
| Autores do histórico (`git log --all --format='%an <%ae>' \| sort -u`) | 2 nomes de usuário, ambos com e-mail `noreply` do GitHub |
| Matrícula real (valor lido do material do enunciado, sem exibir): `git grep -lF`, `git log --all -S`, mensagens | 0 arquivos, 0 commits, 0 mensagens |
| `git status --short` no clone ao fim de tudo | vazio (o `.env` e os volumes ficam fora do Git) |

## Guia seguido ao pé da letra (bloco a bloco)

Ambiente: Windows 11, Docker 29.7.2, Git Bash (`export MSYS_NO_PATHCONV=1`).

| Bloco | O que foi executado | Resultado frente ao "saída esperada" do guia |
|---|---|---|
| Preparação | 8443 livre e rede `mensageiro` inexistente; `read -rs MENSAGEIRO_SENHA && export ...` | como esperado (G2: a entrada veio de um arquivo, não do teclado) |
| 1 | `ls`, `head -30 docker-compose.yml` | **divergência G1** (`README.md` na lista) |
| 2 | `MATRICULA=<teste> scripts/gerar_env.sh`; `docker compose up -d --build`; `docker compose ps` | como esperado: `.env criado (fora do Git).`, 4 `Started`, 4 serviços `Up`, só `proxy` com `0.0.0.0:8443->8443/tcp`, `servidor` com `8000/tcp`; `MATRICULA` do `.env` confere com a informada |
| 3 | `scripts/inicializar_pki.sh`; `x509 -text` da raiz e da intermediária; `ls /pki`; cabeçalho das chaves da AC; contagem de LCRs | como esperado: raiz P-384, `CA:TRUE`, `CRL Sign`, 10 anos, `CN=AC Raiz Mensageiro <matrícula>`; intermediária P-256, `pathlen:0`; chaves cifradas; 2 LCRs |
| 4 | `docker compose exec -T ac sh < b4_ac.sh`; variante `curl` do hospedeiro | conteúdo como esperado (400 sem certificado; TLS 1.3 com 3 níveis; TLS 1.2 recusado, alerta 70; 200 com certificado; `curl --ssl-no-revoke` dá 400 `Server: nginx`); **divergência G4** (volume da saída) |
| 5 | `registrar_usuario.sh` para alice, bruno e eva; `ls -l`; leitura de `chaves.enc`; `diretorio`; `x509 -text` do certificado de Alice (por `<SERIAL>`) | como esperado: 393 B, modo `-rw-------`, nada legível (`False` em todos), diretório lista os 3, CN=alice, `CA:FALSE`, `clientAuth`, `email:alice@cerradosaude.lab` |
| 6 | 8 comandos, `enviar` a `historico` | como esperado: `primeiro contato ... chaves fixadas`, envelope Base64 sem texto, `código do grep: 1`, `1 aceita(s), 0 descartada(s)` duas vezes |
| 7 | 9 cenários e o nome desconhecido | todos `BLOQUEADO` com código 0 e as mesmas mensagens; desconhecido lista 10 e sai com 2 |
| 8 | `scripts/revogar.sh --usuario eva`, `atacar revogado`, `awk` da LCR | como esperado: `revogado: serial ... (keyCompromise)`, reload do proxy, `BLOQUEADO ... pela LCR`, serial e `Key Compromise` na LCR da intermediária |
| 9 | `./testar.sh` | **93/93**, saída 0, 471 s (o guia estima 464 s e `93/93`); grupos na ordem do guia |
| 10 | `grep -n`, `wc -l`, `sed -n` | números de linha idênticos ao guia: 312, 358, 362, 367, 475; 539 linhas |

## Divergências e pendências

- **G1 — Bloco 1, `ls`:** o guia lista `CONTRIBUTING.md ac cliente docker-compose.yml docs proxy scripts servidor testar.sh
  testes`; agora também aparece **`README.md`** (criado depois do ensaio). Inofensivo: atualizar a lista do guia.
- **G2 — Preparação, senha:** `read -rs MENSAGEIRO_SENHA` pede digitação; sem teclado, a entrada veio de um arquivo (`<<<`). O
  comando é o do guia, mas a **digitação interativa não foi exercida** (pendente — a pessoa confere ao gravar).
- **G3 — Bloco 2, matrícula:** usei `MATRICULA=<valor de teste>` no lugar de `<sua>`; a real não foi usada. A conferência do guia
  ("o `.env` tem a sua matrícula") foi feita com `grep -c` e passou para o valor de teste; a pessoa repete com a real.
- **G4 — Bloco 4, tamanho da saída (o guia e o log do ensaio divergem do que foi executado):** o `b4_ac.sh` do guia imprime a
  saída **completa** do `s_client` nos passos 2 e 3 (≈ 100 linhas: certificado PEM, parâmetros do handshake, sessão), e o passo 1
  imprime também a página HTML de erro 400. O ensaio (T-027) rodou o script com filtros (`| grep -E ...`, `| head -12`) que
  **não foram reproduzidos** no `b4_ac.sh` publicado no log e no guia. O conteúdo esperado aparece (400, TLS 1.3, alerta 70, 200),
  mas o vídeo mostraria muito mais texto que o descrito. **Correção sugerida:** ou o guia avisa que a saída é longa, ou usa o
  script filtrado do ensaio (passo 2: `... 2>&1 | grep -E "^ *[0-9] s:|Protocol|Cipher is|Verify return code|^New,"`; passo 3:
  `... 2>&1 | grep -E "alert|Cipher is|error" | head -3`; passos 1 e 4: `... 2>&1 | head -12`). Dono: Cometa (guia) e Mercúrio (log da T-027).
- **G5 — Bloco 2, `up --build` sem cache:** o tempo do build **não foi medido** (as camadas das imagens base estavam em cache;
  o nome da pasta nova gerou imagens novas, mas a partir do cache). Pendente — a pessoa mede ao ensaiar.
- **G6 — PowerShell:** os comandos foram executados no Git Bash; no PowerShell **não foram executados** (os scripts `.sh` exigem
  Git Bash ou WSL). Pendente.
- **G7 — Gravação e tempos:** a gravação não foi feita; os tempos por bloco do guia seguem estimativas (só o bloco 9, 471 s, foi
  medido). A saída do bloco 3 foi resumida por `grep` ao registrar; o guia já a descreve resumida.
- **Observação:** o bloco 9 apaga o estado dos blocos 5 a 8 (D9 do log). Depois dele o ambiente tem os 3 usuários registrados
  de novo e a Eva registrada com certificado novo (válido), não o revogado.
- **Limpeza:** ao fim, a pilha do clone de validação (a oficial, na 8443) foi derrubada com `docker compose down -v`:
  0 contêineres, nenhuma porta 8443 publicada e a rede `mensageiro` removida.
