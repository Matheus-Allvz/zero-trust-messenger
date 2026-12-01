# Tasks — Mensageiro Seguro com Docker (feature 001-mensageiro-seguro)

**Aprovado**: sim (2026-12-01)

> Consome `prd.md` (REQ-001 a REQ-018, 137 ACs congelados), `tdd.md` (§4 a §9, §13) e ADR-001 a ADR-015. Ordem = fases do TDD §13 = etapas do PDF. Cada tarefa é pequena e tem dono e branch: **Plutão** (DevOps: compose, AC, nginx), **Netuno** (servidor), **Marte** (cliente, `cripto.py`), **Mercúrio** (`testar.sh`, pytest, validação a partir de clone limpo), **Cometa** (README e roteiro do vídeo, depois do código, com comandos testados). Lotes sequenciais: nunca dois escritores no mesmo branch.
> Convenção de testes: e2e são funções do `testar.sh` (arquivos em `testes/*.sh`) nomeadas com o prefixo do AC (`AC_001_1_...`); `./testar.sh --so AC_001_1` roda só as funções com esse prefixo e sai ≠ 0 se alguma falhar ou se nenhuma existir. Unitários são pytest em `cliente/tests/` com o prefixo do AC no nome. Cada tarefa que implementa um AC escreve também o teste dele (QA revisa e consolida nas T-019 a T-021).
> Sem constitution no projeto. D1 (tabelas do PDF) e Q-14 (matrícula do `aluno.env`, autorizada pela pessoa) estão resolvidas e não geram tarefa. Premissa técnica que só se confirma executando virou a tarefa de investigação T-003.

## Provas

- Build: `docker compose build`
- AC-001.1 [e2e]: `./testar.sh --so AC_001_1`
- AC-001.2 [e2e]: `./testar.sh --so AC_001_2`
- AC-001.3 [e2e]: `./testar.sh --so AC_001_3`
- AC-001.4 [e2e]: `./testar.sh --so AC_001_4`
- AC-001.5 [e2e]: `./testar.sh --so AC_001_5`
- AC-001.6 [e2e]: `./testar.sh --so AC_001_6`
- AC-001.7 [e2e]: `./testar.sh --so AC_001_7`
- AC-001.8 [e2e]: `./testar.sh --so AC_001_8`
- AC-001.9 [e2e]: `./testar.sh --so AC_001_9`
- AC-002.1 [e2e]: `./testar.sh --so AC_002_1`
- AC-002.2 [e2e]: `./testar.sh --so AC_002_2`
- AC-002.3 [e2e]: `./testar.sh --so AC_002_3`
- AC-002.4 [e2e]: `./testar.sh --so AC_002_4`
- AC-002.5 [e2e]: `./testar.sh --so AC_002_5`
- AC-002.6 [e2e]: `./testar.sh --so AC_002_6`
- AC-002.7 [e2e]: `./testar.sh --so AC_002_7`
- AC-003.1 [e2e]: `./testar.sh --so AC_003_1`
- AC-003.2 [e2e]: `./testar.sh --so AC_003_2`
- AC-003.3 [e2e]: `./testar.sh --so AC_003_3`
- AC-003.4 [e2e]: `./testar.sh --so AC_003_4`
- AC-003.5 [e2e]: `./testar.sh --so AC_003_5`
- AC-003.6 [e2e]: `./testar.sh --so AC_003_6`
- AC-003.7 [e2e]: `./testar.sh --so AC_003_7`
- AC-003.8 [e2e]: `./testar.sh --so AC_003_8`
- AC-003.9 [e2e]: `./testar.sh --so AC_003_9`
- AC-003.10 [e2e]: `./testar.sh --so AC_003_10`
- AC-004.1 [e2e]: `./testar.sh --so AC_004_1`
- AC-004.2 [e2e]: `./testar.sh --so AC_004_2`
- AC-004.3 [e2e]: `./testar.sh --so AC_004_3`
- AC-004.4 [e2e]: `./testar.sh --so AC_004_4`
- AC-004.5 [e2e]: `./testar.sh --so AC_004_5`
- AC-005.1 [e2e]: `./testar.sh --so AC_005_1`
- AC-005.2 [e2e]: `./testar.sh --so AC_005_2`
- AC-005.3 [e2e]: `./testar.sh --so AC_005_3`
- AC-005.4 [e2e]: `./testar.sh --so AC_005_4`
- AC-005.5 [e2e]: `./testar.sh --so AC_005_5`
- AC-005.6 [e2e]: `./testar.sh --so AC_005_6`
- AC-005.7 [e2e]: `./testar.sh --so AC_005_7`
- AC-005.8 [e2e]: `./testar.sh --so AC_005_8`
- AC-005.9 [e2e]: `./testar.sh --so AC_005_9`
- AC-006.1 [e2e]: `./testar.sh --so AC_006_1`
- AC-006.2 [e2e]: `./testar.sh --so AC_006_2`
- AC-006.3 [e2e]: `./testar.sh --so AC_006_3`
- AC-007.1 [e2e]: `./testar.sh --so AC_007_1`
- AC-007.2 [e2e]: `./testar.sh --so AC_007_2`
- AC-007.3 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_007_3`
- AC-007.4 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_007_4`
- AC-007.5 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_007_5`
- AC-007.6 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_007_6`
- AC-007.7 [e2e]: `./testar.sh --so AC_007_7`
- AC-007.8 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_007_8`
- AC-007.9 [e2e]: `./testar.sh --so AC_007_9`
- AC-008.1 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_008_1`
- AC-008.2 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_008_2`
- AC-008.3 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_008_3`
- AC-008.4 [e2e]: `./testar.sh --so AC_008_4`
- AC-008.5 [e2e]: `./testar.sh --so AC_008_5`
- AC-008.6 [e2e]: `./testar.sh --so AC_008_6`
- AC-009.1 [e2e]: `./testar.sh --so AC_009_1`
- AC-009.2 [e2e]: `./testar.sh --so AC_009_2`
- AC-009.3 [e2e]: `./testar.sh --so AC_009_3`
- AC-009.4 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_009_4`
- AC-009.5 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_009_5`
- AC-009.6 [e2e]: `./testar.sh --so AC_009_6`
- AC-009.7 [e2e]: `./testar.sh --so AC_009_7`
- AC-010.1 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_010_1`
- AC-010.2 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_010_2`
- AC-010.3 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_010_3`
- AC-010.4 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_010_4`
- AC-010.5 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_010_5`
- AC-010.6 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_010_6`
- AC-010.7 [e2e]: `./testar.sh --so AC_010_7`
- AC-010.8 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_010_8`
- AC-010.9 [e2e]: `./testar.sh --so AC_010_9`
- AC-010.10 [e2e]: `./testar.sh --so AC_010_10`
- AC-011.1 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_011_1`
- AC-011.2 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_011_2`
- AC-011.3 [e2e]: `./testar.sh --so AC_011_3`
- AC-011.4 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_011_4`
- AC-011.5 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_011_5`
- AC-011.6 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_011_6`
- AC-011.7 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_011_7`
- AC-011.8 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_011_8`
- AC-011.9 [e2e]: `./testar.sh --so AC_011_9`
- AC-011.10 [e2e]: `./testar.sh --so AC_011_10`
- AC-011.11 [e2e]: `./testar.sh --so AC_011_11`
- AC-012.1 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_012_1`
- AC-012.2 [e2e]: `./testar.sh --so AC_012_2`
- AC-012.3 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_012_3`
- AC-012.4 [e2e]: `./testar.sh --so AC_012_4`
- AC-013.1 [e2e]: `./testar.sh --so AC_013_1`
- AC-013.2 [e2e]: `./testar.sh --so AC_013_2`
- AC-013.3 [e2e]: `./testar.sh --so AC_013_3`
- AC-013.4 [e2e]: `./testar.sh --so AC_013_4`
- AC-014.1 [e2e]: `./testar.sh --so AC_014_1`
- AC-014.2 [e2e]: `./testar.sh --so AC_014_2`
- AC-014.3 [e2e]: `./testar.sh --so AC_014_3`
- AC-014.4 [e2e]: `./testar.sh --so AC_014_4`
- AC-014.5 [e2e]: `./testar.sh --so AC_014_5`
- AC-014.6 [e2e]: `./testar.sh --so AC_014_6`
- AC-014.7 [e2e]: `./testar.sh --so AC_014_7`
- AC-015.1 [e2e]: `./testar.sh --so AC_015_1`
- AC-015.2 [e2e]: `./testar.sh --so AC_015_2`
- AC-015.3 [e2e]: `./testar.sh --so AC_015_3`
- AC-015.4 [e2e]: `./testar.sh --so AC_015_4`
- AC-015.5 [e2e]: `./testar.sh --so AC_015_5`
- AC-015.6 [e2e]: `./testar.sh --so AC_015_6`
- AC-015.7 [e2e]: `./testar.sh --so AC_015_7`
- AC-015.8 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_015_8`
- AC-018.4 [unit]: `docker compose exec -T cliente python -m pytest -q tests -k AC_018_4`
- AC-018.6 [e2e]: `./testar.sh --so AC_018_6`
- AC-018.7 [e2e]: `./testar.sh --so AC_018_7`


## Verificação manual

Os ACs de verificação manual (REQ-016, REQ-017, e os de varredura e de imagem do REQ-018) não têm linha em Provas; são conferidos por checklist nas T-022 a T-024.

---

## Fase 1 — Base e riscos (PDF Etapa 1)

### T-000 — Commitar o planejamento e juntar à `main`
- What: commitar ADR-001 a ADR-015, RFC-001, RFC-002, `prd.md`, `tdd.md` e este `tasks.md` na branch `docs/planejamento` e integrá-la à `main` depois da aprovação do revisor.
- Where: `.aracne/spec/001-mensageiro-seguro/`, `docs/`, `CONTRIBUTING.md`.
- Satisfies: infra — registra o planejamento no repositório antes de qualquer código; sem dependência de código.
- Depends on: —
- Reuses: convenção de branches e commits do `CONTRIBUTING.md`.
- Done when: a branch `docs/planejamento` tem os documentos commitados (`T-000: <resumo>`); nenhuma chave, senha, `.env`, volume, PDF ou item de "Outras Atividades" está versionado; nenhum commit tem coautoria de ferramentas automáticas; a `main` contém a branch depois da aprovação do revisor.
- Tests: —
- Gate: `git ls-files` sem `.env`, `*.key`, `*.pdf` nem `Outras Atividades/`; `git log` sem coautoria de ferramentas automáticas (trailer de coautoria).
- Branch: `docs/planejamento` (CONTRIBUTING.md); commit `T-000: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Plutão
- Status: todo

### T-001 — Compose, Dockerfiles e higiene do repositório
- Branch: `etapa-1-docker`; commit `T-001: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Plutão
- What: criar o ambiente vazio dos 4 serviços com rede, alias, única porta 8443, volumes, `.gitignore`/`.gitattributes`/`.dockerignore`, `.env.exemplo` sem valores e `scripts/gerar_env.sh` (gera segredos com `openssl rand`).
- Where: `docker-compose.yml`, `ac/Dockerfile`, `proxy/Dockerfile`, `servidor/Dockerfile`, `cliente/Dockerfile`, `servidor/requirements.txt`, `cliente/requirements.txt`, `.env.exemplo`, `.gitignore`, `.gitattributes`, `.dockerignore`, `scripts/gerar_env.sh`.
- Satisfies: REQ-001 (AC-001.1, AC-001.2, AC-001.3, AC-001.4, AC-001.5, AC-001.6, AC-001.7, AC-001.8, AC-001.9); REQ-018 (AC-018.3, AC-018.5)
- Depends on: T-000
- Reuses: TDD §4.2 (tabela de pastas e volumes); ADR-015, ADR-014.
- Done when: `docker compose up -d` a partir do clone com `.env` gerado deixa `docker compose ps` com 4 serviços em execução, só `8443` publicada, `servidor` com `expose: 8000`, `cliente` com `sleep infinity`, alias `mensageiro.lab` no `proxy`, 5 volumes nomeados mais `ac_dados`, `pki_publico`, `proxy_dados`, `servidor_dados`; nenhum Dockerfile faz `COPY` de chave ou `.env`; imagens Python partem de `python:3.12-slim` com versões fixas.
- Tests: [e2e] (funções `AC_001_*` e `AC_018_*` ficam para T-002 e T-019; aqui basta o Done when)
- Gate: `docker compose build` passa; `.gitignore` cobre `.env`, `volumes/`, `*.key`, `*.pem` gerados.
- Status: todo
- Restrições: rede única `mensageiro`; `proxy` publica só `8443:8443`; versões exatas de `cryptography`, `requests`, `flask`, `gunicorn` e `pytest` fixadas aqui; nginx e debian slim com tag fixa; `.gitattributes` com `eol=lf`; `.env` nunca no Git e a matrícula só nele.

### T-002 — Harness do `testar.sh` e testes do ambiente (Etapa 1)
- Branch: `etapa-1-docker`; commit `T-002: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Mercúrio
- What: criar `testar.sh` com a função `teste "<nome>" <comando>` (imprime `OK`/`FALHOU`, conta, imprime `N/M testes aprovados`, sai ≠ 0 se algum falhar), o filtro `--so <prefixo>` e o grupo "Ambiente".
- Where: `testar.sh`, `testes/00_ambiente.sh`.
- Satisfies: REQ-001 (AC-001.1, AC-001.2, AC-001.3, AC-001.4, AC-001.5, AC-001.6, AC-001.7, AC-001.8, AC-001.9); REQ-015 (AC-015.5, AC-015.6)
- Depends on: T-001
- Reuses: função `testar(descricao, condicao)` do notebook 2FA (padrão `OK`/`FALHA`); TDD §9.
- Done when: `./testar.sh --so AC_001_1` a `AC_001_9` passam; `./testar.sh --so AC_999` (nenhum teste) sai ≠ 0; cada teste imprime `OK` ou `FALHOU` e o final imprime o total.
- Tests: [e2e]
- Gate: `bash -n testar.sh` sem erro.
- Status: todo
- Restrições: acesso ao `servidor` pelo hospedeiro deve falhar (AC-001.7); nomes dos testes com prefixo `AC_NNN_M_`.

### T-003 — Investigação dos riscos R4 (versão), R5 e R6 (prova rápida, só depende da T-001)
- Branch: `etapa-1-docker`; commit `T-003: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Mercúrio
- What: confirmar executando que `cryptography` fixada roda em `python:3.12-slim` (parte de R4), que `/dev/shm` do `cliente` comporta a chave exportada (R5) e que scripts `.sh` com CRLF são evitados (R6). A parte de R4 sobre `verify_directly_issued_by` e o R1 (nginx com certificado ausente) ficam na T-026, que precisa da AC e do proxy prontos.
- Where: `docs/riscos-confirmados.md` (resultado de cada item, com o comando e a saída resumida, sem segredo).
- Satisfies: infra — fecha as premissas R4 (versão), R5 e R6 do TDD §12 antes de depender delas.
- Depends on: T-001
- Reuses: TDD §12.
- Done when: o documento diz, para cada um dos 3 itens, "confirmado" ou "não confirmado + fallback adotado".
- Tests: —
- Gate: nenhum segredo ou chave no documento.
- Status: todo

## Fase 2 — AC (PDF Etapa 2)

### T-004 — Raiz P-384 com chave protegida
- Branch: `etapa-2-icp`; commit `T-004: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Plutão
- What: escrever `_comum.sh`, os perfis `raiz.cnf`/`intermediaria.cnf` e `criar_raiz.sh` (chave P-384 cifrada, autoassinada, SHA-384, 3650 dias, CN `AC Raiz Mensageiro <matrícula>` lida do ambiente).
- Where: `ac/openssl/raiz.cnf`, `ac/openssl/intermediaria.cnf`, `ac/scripts/_comum.sh`, `ac/scripts/criar_raiz.sh`.
- Satisfies: REQ-002 (AC-002.1, AC-002.2, AC-002.3, AC-002.4, AC-002.7)
- Depends on: T-001, T-002
- Reuses: `raiz.cnf`, `t3_ac_raiz.sh`, `_comum.sh` do `trabalho.zip` (ajustes do TDD §4.3: `-aes256`, CN novo, variáveis do ambiente).
- Done when: `openssl x509 -text` da raiz mostra P-384, validade de 10 anos, `basicConstraints critical CA:TRUE`, `keyUsage critical keyCertSign, cRLSign` e CN com a matrícula do ambiente; a chave começa com `BEGIN ENCRYPTED PRIVATE KEY`.
- Tests: [e2e] (`AC_002_1`, `AC_002_2`, `AC_002_3`, `AC_002_4`, `AC_002_7` em `testes/10_pki.sh`)
- Gate: script roda 2 vezes sem estragar a AC; nenhuma chave ou matrícula versionada.
- Status: todo
- Restrições: senhas por `-passin/-passout env:`; sem matrícula em arquivo versionado (reserva `000000` com aviso, TDD §4.2).

### T-005 — Intermediária P-256, LCRs e cadeia
- Branch: `etapa-2-icp`; commit `T-005: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Plutão
- What: `criar_intermediaria.sh`: chave P-256 cifrada, CSR, emissão pela raiz (`CA:TRUE`, `pathlen:0`, 1825 dias), LCR da raiz gerada uma única vez (3650 dias), primeira LCR da intermediária, montagem de `crl.pem`, `raiz.pem`, `intermediaria.pem`, `acs-confiaveis.pem` em `pki_publico`, e verificação da cadeia.
- Where: `ac/scripts/criar_intermediaria.sh`.
- Satisfies: REQ-002 (AC-002.5, AC-002.6, AC-002.7); REQ-004 (AC-004.5)
- Depends on: T-004
- Reuses: `t4_ac_intermediaria.sh` e `intermediaria.cnf` (TDD §4.3).
- Done when: a intermediária mostra P-256, `CA:TRUE`, `pathlen:0`; `crl.pem` contém duas LCRs (raiz e intermediária); a chave da raiz não é mais usada por nenhum outro script (conferido por `grep` no `ac/scripts`).
- Tests: [e2e] (`AC_002_5`, `AC_002_6`, `AC_004_5`)
- Gate: `openssl verify` da intermediária contra a raiz dá OK.
- Status: todo
- Restrições: chave da intermediária também cifrada; LCR da raiz criada só neste script.

### T-006 — `emitir.sh` com recusas e certificados do servidor e dos usuários
- Branch: `etapa-2-icp`; commit `T-006: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Plutão
- What: `emitir.sh <servidor|usuario> <id> [email]` lendo o CSR do stdin e imprimindo o PEM; recusas na ordem do TDD §4.3 (CSR legível, assinatura válida, chave EC P-256, CN = id e regex do ADR-009, sem `CA:TRUE` nem extensões); perfis `v3_servidor` e `v3_cliente` (SAN, EKU, validade); cópia por número de série.
- Where: `ac/scripts/emitir.sh`, `ac/openssl/intermediaria.cnf`.
- Satisfies: REQ-003 (AC-003.1, AC-003.2, AC-003.3, AC-003.4, AC-003.5, AC-003.6, AC-003.7, AC-003.9, AC-003.10); REQ-004 (AC-004.1, AC-004.2, AC-004.3)
- Depends on: T-005
- Reuses: `t5_servidor.sh`, `t7_cliente.sh` (parte `openssl ca`) e `v3_servidor`/`v3_cliente` do zip; SAN com e-mail é novo.
- Done when: servidor sai com SAN `DNS:mensageiro.lab`, `serverAuth`, 90 dias; usuário sai com `clientAuth`, CN = id e SAN `email:<id>@cerradosaude.lab`; `openssl verify -CAfile raiz.pem -untrusted intermediaria.pem` dá OK; CSR com assinatura adulterada e CSR com `CA:TRUE` saem com código ≠ 0 e mensagem explícita; existe base de emitidos (`index.txt` e cópia por serial).
- Tests: [e2e] (`AC_003_1`, `AC_003_2`, `AC_003_3`, `AC_003_4`, `AC_003_5`, `AC_003_6`, `AC_003_7`, `AC_003_9`, `AC_003_10`, `AC_004_1`, `AC_004_2`, `AC_004_3`)
- Gate: o e2e cobre os dois CSR inválidos; `copy_extensions = none` mantido.
- Status: todo
- Restrições: validade 90 dias (servidor) e 365 dias (usuário); extensões nunca vêm do CSR; ids no regex do ADR-009 (`alice`, `bruno`, `eva`, e-mail `<id>@cerradosaude.lab`).

### T-007 — Revogação por serial e LCR da intermediária
- Branch: `etapa-2-icp`; commit `T-007: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Plutão
- What: `revogar.sh <serial> | --usuario <id>` (normaliza o serial, confere no `index.txt`, marca `keyCompromise`, chama `gerar_lcr.sh` e `nginx -s reload` no `proxy`) e `gerar_lcr.sh` (só a LCR da intermediária, 30 dias, remonta `crl.pem` de forma atômica).
- Where: `ac/scripts/revogar.sh`, `ac/scripts/gerar_lcr.sh`, `scripts/revogar.sh`, `scripts/gerar_lcr.sh`.
- Satisfies: REQ-004 (AC-004.4, AC-004.5)
- Depends on: T-006
- Reuses: `t8_revogacao.sh` do zip (revoga por arquivo; adaptar para localizar por serial).
- Done when: revogar o serial de um certificado emitido o marca `R` no `index.txt` e gera nova `crl.pem` com as duas listas; serial inexistente retorna ≠ 0; `gerar_lcr.sh` não usa a chave da raiz.
- Tests: [e2e] (`AC_004_4`, `AC_004_5`)
- Gate: `crl.pem` verificada por `openssl crl -verify` para as duas listas.
- Status: todo

### T-008 — Orquestração da PKI no hospedeiro
- Branch: `etapa-2-icp`; commit `T-008: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Plutão
- What: `scripts/inicializar_pki.sh [--recriar]` (cria raiz e intermediária, apaga os volumes no `--recriar`, reinicia o `proxy`), `scripts/emitir_servidor.sh` (leva o CSR do `proxy` à AC e devolve `fullchain.pem`) e `scripts/emitir_usuario.sh`.
- Where: `scripts/inicializar_pki.sh`, `scripts/emitir_servidor.sh`, `scripts/emitir_usuario.sh`.
- Satisfies: REQ-003 (AC-003.1, AC-003.8); REQ-015 (AC-015.1)
- Depends on: T-007
- Reuses: ADR-005 (`docker compose exec -T`); TDD §4.3 e §9.
- Done when: `inicializar_pki.sh --recriar` roda duas vezes seguidas sem erro, o número de série da raiz muda entre execuções e `emitir_servidor.sh` devolve um `fullchain.pem` válido para o CSR do `proxy` (que espera por ele); a prova de que o nginx sobe com esse `fullchain.pem` fica na T-009.
- Tests: [e2e] (`AC_015_1`)
- Gate: scripts com `set -euo pipefail` e sem senha na linha de comando.
- Status: todo

## Fase 3 — Proxy e servidor (PDF Etapa 3)

### T-009 — Proxy nginx com TLS 1.3, mTLS, LCR e cabeçalhos de identidade
- Branch: `etapa-3-mtls`; commit `T-009: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Plutão
- What: `nginx.conf.modelo` e `entrypoint.sh` (gera chave P-256 cifrada e CSR do servidor na primeira partida, espera `fullchain.pem`, `crl.pem` e segredos, grava a configuração final e o `ssl_password_file` na tmpfs).
- Where: `proxy/nginx.conf.modelo`, `proxy/entrypoint.sh`, `proxy/Dockerfile`.
- Satisfies: REQ-005 (AC-005.1, AC-005.2, AC-005.3, AC-005.4, AC-005.5, AC-005.6, AC-005.7, AC-005.8); REQ-006 (AC-006.1)
- Depends on: T-001, T-006, T-007, T-008
- Reuses: `web/lab.conf` do zip (mudanças da tabela do TDD §4.4).
- Done when: `openssl s_client -connect mensageiro.lab:8443` mostra TLS 1.3 e cadeia de 3 níveis; `-tls1_2` é recusado; sem certificado, com certificado de outra AC e com certificado revogado são recusados; com o certificado de Alice é aceito e o servidor recebe `X-Proxy-Token`, `X-Cliente-Verify`, `X-Cliente-DN`, `X-Cliente-Serial`, `X-Cliente-CN` definidos pelo nginx.
- Tests: [e2e] (`AC_005_1`, `AC_005_2`, `AC_005_3`, `AC_005_4`, `AC_005_5`, `AC_005_6`, `AC_005_7`, `AC_005_8`, `AC_006_1`)
- Gate: o token não está na imagem nem no volume.
- Status: todo
- Restrições: `listen 8443 ssl`; `ssl_protocols TLSv1.3`; `ssl_verify_client on`; `ssl_verify_depth 2`; `ssl_crl` com raiz e intermediária; `client_max_body_size 128k`; chave do servidor cifrada (ADR-004).

### T-010 — API do servidor com os três portões
- Branch: `etapa-3-mtls`; commit `T-010: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Netuno
- What: `app.py` Flask + gunicorn com os portões (token, `SUCCESS`, CN) e as rotas `/saude`, `/pacotes`, `/mensagens`, `/lcr`, persistência em JSON atômico sob trava.
- Where: `servidor/app.py`, `servidor/Dockerfile`, `servidor/requirements.txt`.
- Satisfies: REQ-006 (AC-006.2, AC-006.3); REQ-008 (AC-008.4, AC-008.5, AC-008.6); REQ-010 (AC-010.7, AC-010.9, AC-010.10); REQ-018 (AC-018.6)
- Depends on: T-001
- Reuses: contratos do TDD §4.5 e ADR-002, ADR-003.
- Done when: requisição sem token, sem `X-Cliente-Verify`, com valor ≠ `SUCCESS` ou com CN divergente do DN dá 403 com o código do TDD; `PUT /pacotes/<id>` com id ≠ CN dá 403 `id_diferente_do_cn`; `POST /mensagens` com `de` ≠ CN dá 403 `remetente_diferente_do_cn`; envelope válido dá 201 e fica na caixa do destinatário; o servidor não importa nada de criptografia nem guarda chave privada; a prova roda isolada, com requisições HTTP feitas a partir do contêiner `proxy` com `X-Proxy-Token` e `X-Cliente-*` montados à mão (os e2e `AC_006_*`, `AC_008_4` a `AC_008_6`, `AC_010_7`, `AC_010_9`, `AC_010_10` e `AC_018_6` usam esse caminho; a T-014 e a T-015 repetem pela CLI).
- Tests: [e2e] (`AC_006_2`, `AC_006_3`, `AC_008_4`, `AC_008_5`, `AC_008_6`, `AC_010_7`, `AC_010_9`, `AC_010_10`, `AC_018_6`)
- Gate: ids validados por regex; nome de arquivo gerado pelo servidor.
- Status: todo
- Restrições: erros `{"erro":"<codigo>","detalhe":"<texto>"}`; limites 16 KiB (pacote) e 64 KiB (envelope); estrutura exata dos campos; comparação do token em tempo constante. Remoção de envelope (contrato do ADR-016, que substitui o ADR-002 e o ADR-013 nesse ponto, e do TDD §4.5): `POST /mensagens` responde 201 com `{"id","armazenamento_id"}`; `GET /mensagens` devolve cada item como `{"armazenamento_id":"<nome gerado pelo servidor>","envelope":{...}}` e `DELETE /mensagens/<armazenamento_id>` usa esse identificador (não o `id` do cabeçalho), para que um envelope alterado direto no volume, com `id` adulterado, também possa ser removido pelo dono da caixa. O `proxy` precisa de `curl` para a prova isolada (conferir na imagem).

### T-026 — Investigação dos riscos R4 (cadeia real) e R1 (nginx com cliente rejeitado)
- Branch: `etapa-3-mtls`; commit `T-026: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Mercúrio
- What: confirmar executando que `verify_directly_issued_by` da `cryptography` aceita a cadeia da ICP real gerada pelos scripts da AC (fallback: comparar a assinatura da folha com a chave pública do emissor, ainda por `cryptography`) e registrar o que o nginx escolhido faz com certificado ausente, de outra AC e revogado (HTTP 400 ou alerta TLS), conferindo com `s_client` e com `requests`.
- Where: `docs/riscos-confirmados.md` (seção própria, sem segredo).
- Satisfies: infra — fecha as premissas R4 (cadeia) e R1 do TDD §12 antes de a T-012 e a T-017 dependerem delas.
- Depends on: T-005, T-009, T-007
- Reuses: TDD §12; ADR-008.
- Done when: o documento diz, para cada um dos 2 itens, "confirmado" ou "não confirmado + fallback adotado".
- Tests: —
- Gate: nenhum segredo ou chave no documento.
- Status: todo

## Fase 4 — Cliente base (PDF Etapa 4)

### T-011 — `cripto.py`: canonização, arquivo de chaves e estado cifrados
- Branch: `etapa-4-chaves`; commit `T-011: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Marte
- What: `canonizar`, `b64e`/`b64d`, `gerar_chaves`, `cifrar_arquivo_chaves`/`abrir_arquivo_chaves`, `cifrar_estado`/`abrir_estado`, `ErroAbertura` com mensagem única.
- Where: `cliente/cripto.py`, `cliente/tests/test_arquivo_chaves.py`, `cliente/tests/test_canonizacao.py`.
- Satisfies: REQ-007 (AC-007.3, AC-007.4, AC-007.5, AC-007.6, AC-007.8)
- Depends on: T-003
- Reuses: padrão `cifrar`/`decifrar` com AAD do Cofre-AES, reescrito com `cryptography` e `Scrypt`.
- Done when: o arquivo segue §5.1 do TDD (versão, sal 16 B, nonce 12 B, AES-256-GCM, AAD = id); scrypt n=2^15, r=8, p=1; senha errada, arquivo ausente ou corrompido ou id trocado levam à mesma mensagem "Não foi possível abrir as chaves."
- Tests: [unit]
- Gate: `pytest` passa; só `cryptography` e biblioteca padrão para cripto.
- Status: todo
- Restrições: AAD do estado `mensageiro-v1|estado|<id>`; JSON canônico com chaves ordenadas, separadores `,` e `:`, ASCII com escapes.

### T-012 — `pki.py`: CSR, cadeia, LCR e revogação no cliente
- Branch: `etapa-4-chaves`; commit `T-012: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Marte
- What: `criar_csr`, `validar_cadeia`, `validar_lcr`, `revogado`, `exportar_p256_cifrada`.
- Where: `cliente/pki.py`, `cliente/cripto.py`, `cliente/tests/test_pki.py`.
- Satisfies: REQ-009 (AC-009.1, AC-009.2, AC-009.3); REQ-011 (AC-011.3)
- Depends on: T-011, T-006, T-026
- Reuses: contratos do TDD §4.7 e ADR-007.
- Done when: cadeia folha → intermediária → raiz verificada explicitamente, validade, `pathlen`, EKU `clientAuth` e CN = id; LCR vencida é erro; certificado revogado (por serial e emissor) é reconhecido.
- Tests: [e2e] (`AC_009_1`, `AC_009_2`, `AC_009_3`, `AC_011_3` ficam em `testes/40_mensagens.sh` na T-016/T-017)
- Gate: `pytest` de PKI passa (cadeia, validade, LCR vencida, revogado).
- Status: todo
- Restrições: DN `C=BR, O=Rede Cerrado Saude, CN=<id>`; o CSR leva só o DN, sem SAN nem outras extensões (o e-mail no SAN é acrescentado pela AC no `emitir.sh`, que recusa CSR com extensões).

### T-013 — Pacote público e `rede.py`
- Branch: `etapa-4-chaves`; commit `T-013: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Marte
- What: `montar_pacote` (duas assinaturas), `impressao`, `validar_pacote` e a sessão HTTPS (`rede.py`) com confiança só na raiz, TLS ≥ 1.3 e chave P-256 exportada cifrada em `/dev/shm` apagada em `finally`.
- Where: `cliente/cripto.py`, `cliente/rede.py`, `cliente/tests/test_pacote.py`.
- Satisfies: REQ-005 (AC-005.9); REQ-007 (AC-007.9); REQ-008 (AC-008.1, AC-008.2, AC-008.3)
- Depends on: T-012, T-010
- Reuses: TDD §5.2 e ADR-010.
- Done when: o pacote tem os campos de §5.2 e as assinaturas Ed25519 e ECDSA-SHA256; adulteração de qualquer campo é rejeitada; a chave P-256 nunca fica em claro no disco (o arquivo em `/dev/shm` é cifrado e removido).
- Tests: [unit] (`AC_008_1`, `AC_008_2`, `AC_008_3`) e [e2e] (`AC_005_9`, `AC_007_9`)
- Gate: `pytest` passa.
- Status: todo

### T-014 — Comandos `registrar`, `instalar-certificado`, `publicar`, `diretorio` e `registrar_usuario.sh`
- Branch: `etapa-4-chaves`; commit `T-014: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Marte
- What: a CLI `mensageiro.py` desses 4 comandos e `scripts/registrar_usuario.sh <id>` que encadeia os passos imprimindo cada comando.
- Where: `cliente/mensageiro.py`, `scripts/registrar_usuario.sh`.
- Satisfies: REQ-003 (AC-003.8); REQ-007 (AC-007.1, AC-007.2, AC-007.7, AC-007.9); REQ-008 (AC-008.4, AC-008.5, AC-008.6); REQ-018 (AC-018.7)
- Depends on: T-013, T-008
- Reuses: fluxo de ADR-005 e TDD §4.3/§4.6.
- Done when: `registrar_usuario.sh` para alice, bruno e eva termina com certificado instalado e pacote publicado; `chaves.enc` não tem trecho legível; `diretorio` lista Alice e Bruno; Eva publicando como `bruno` é recusada; nenhuma chave privada sai do volume do cliente.
- Tests: [e2e] (`AC_007_1`, `AC_007_2`, `AC_007_7`, `AC_003_8`, `AC_018_7`)
- Gate: senha por `MENSAGEIRO_SENHA` ou `getpass`; log sem chave.
- Restrições: o `registrar` grava um CSR só com o DN, sem SAN (o e-mail `<id>@cerradosaude.lab` é acrescentado pela AC); um CSR com extensões seria recusado pelo `emitir.sh`.
- Status: todo

## Fase 5 — Mensagens (PDF Etapas 5 e 6)

### T-015 — Envio: `montar_envelope`, TOFU e `enviar`
- Branch: `etapa-5-envio`; commit `T-015: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Marte
- What: `montar_envelope` (efêmera X25519, HKDF-SHA256 com `info` `mensageiro-v1|<de>|<para>`, AES-256-GCM com AAD, Ed25519) e o comando `enviar` com a ordem do TDD §7.1 e `--aceitar-chave-nova`.
- Where: `cliente/cripto.py`, `cliente/mensageiro.py`, `cliente/tests/test_envelope.py`.
- Satisfies: REQ-009 (AC-009.4, AC-009.5, AC-009.6, AC-009.7); REQ-010 (AC-010.1, AC-010.2, AC-010.3, AC-010.4, AC-010.5, AC-010.6, AC-010.8)
- Depends on: T-014, T-011
- Reuses: TDD §5.3 e §7.1; ADR-011.
- Done when: efêmera nova por envio e descartada; cabeçalho com versão, de, para, id de 16 B, momento, efêmera pública e sal; nonce de 12 B; assinatura sobre `cab‖nonce‖cifrado`; dois envios do mesmo texto diferem em tudo; chave fixada diferente interrompe o envio sem a opção explícita; qualquer falha de validação antes da cifragem não envia nada.
- Tests: [unit] (`AC_010_1`, `AC_010_2`, `AC_010_3`, `AC_010_4`, `AC_010_5`, `AC_010_6`, `AC_010_8`, `AC_009_4`, `AC_009_5`) e [e2e] (`AC_009_6`, `AC_009_7`, `AC_010_7`, `AC_010_9`, `AC_010_10`)
- Gate: `pytest` passa.
- Status: todo
- Restrições: HKDF sal de 16 B, saída 32 B; texto UTF-8 até 8 KiB; fixação antes da cadeia. O passo 0 do envio valida só a estrutura do pacote; a igualdade `corpo.id` = destinatário fica no passo 2 (cadeia e vínculo), depois da checagem de fixação, senão o `trocar-chave` (AC-014.6) cairia em erro de id e não mostraria o alerta de chave alterada.

### T-016 — Recebimento: `abrir_envelope`, `receber`, estado e log
- Branch: `etapa-6-recebimento`; commit `T-016: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Marte
- What: `abrir_envelope` com as verificações 0 a 6 em ordem, `MensagemDescartada(codigo, motivo, detalhe)`, chave derivada em `bytearray` zerado, `receber`, `historico`, `estado.enc`, `mensageiro.log` e `DELETE /mensagens/<armazenamento_id>` (identificador gerado pelo servidor e devolvido em `GET /mensagens`; ADR-016).
- Where: `cliente/cripto.py`, `cliente/mensageiro.py`, `cliente/tests/test_recebimento.py`.
- Satisfies: REQ-011 (AC-011.1, AC-011.2, AC-011.4, AC-011.5, AC-011.6, AC-011.7, AC-011.8, AC-011.9, AC-011.10, AC-011.11); REQ-012 (AC-012.1, AC-012.2, AC-012.3, AC-012.4)
- Depends on: T-015
- Reuses: TDD §7.2; ADR-012, ADR-013.
- Done when: cada verificação 1 a 6 descarta com o código e o motivo da tabela; a ordem é provada por caso com duas falhas; a assinatura é verificada antes da decifragem; 1 byte alterado é recusado; Bruno lê a mensagem de Alice; Eva não decifra a de Bruno; o detalhe técnico vai só para o log; mensagens guardadas só em `estado.enc`.
- Tests: [unit] (`AC_011_1`, `AC_011_2`, `AC_011_4`, `AC_011_5`, `AC_011_6`, `AC_011_7`, `AC_011_8`, `AC_012_1`, `AC_012_3`) e [e2e] (`AC_011_3`, `AC_011_9`, `AC_011_10`, `AC_011_11`, `AC_012_2`, `AC_012_4`)
- Gate: `pytest` passa; log sem texto de mensagem nem chave.
- Status: todo
- Restrições: janela entre −7 dias e +5 min; id só entra no registro depois das 6 verificações. `receber` chama `DELETE /mensagens/<armazenamento_id>` com o identificador devolvido pelo `GET /mensagens` (ver T-010; ADR-016, que substitui o ADR-002 e o ADR-013 nesse ponto), inclusive para envelope descartado como `malformado` ou com `id` adulterado. Fixação no primeiro contato com um remetente: se ainda não há impressão fixada dele, o cliente fixa o SHA-256 das chaves do remetente somente depois de as 6 verificações passarem; se já há impressão e ela difere, a verificação 2 descarta com subcausa `chave_alterada`.

## Fase 6 — Ataques (PDF Etapa 7)

### T-017 — `atacar`: cenários de transporte e publicação
- Branch: `etapa-7-ataques`; commit `T-017: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Netuno
- What: `ataques.py` com `sem-certificado`, `ac-falsa`, `publicar-como-bruno`, `revogado`, o dispatcher `atacar <cenario>` (desconhecido lista os 10 e sai com 2) e a linha-padrão `[ataque <cenario>] BLOQUEADO — <motivo>`.
- Where: `cliente/ataques.py`, `cliente/mensageiro.py`.
- Satisfies: REQ-013 (AC-013.1, AC-013.2, AC-013.3, AC-013.4); REQ-014 (AC-014.7)
- Depends on: T-016, T-007
- Reuses: TDD §8; ADR-008.
- Done when: os 4 cenários imprimem `BLOQUEADO` com código 0 e `FALHOU — NÃO BLOQUEADO` com código 1 quando a defesa falha; `revogado` sem revogação prévia imprime `FALHOU — certificado ainda não revogado`.
- Tests: [e2e] (`AC_013_1`, `AC_013_2`, `AC_013_3`, `AC_013_4`, `AC_014_7`)
- Gate: cada cenário limpa o que criou.
- Status: todo
- Restrições: recusa do proxy = erro ou alerta TLS, queda de conexão ou HTTP 400 com `Server: nginx` (ADR-008).

### T-018 — `atacar`: cenários de mensagem
- Branch: `etapa-7-ataques`; commit `T-018: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Netuno
- What: `ler-servidor`, `adulterar`, `redirecionar`, `repetir`, `falsificar`, `trocar-chave` com a fixture Alice→Bruno e acesso ao volume do servidor em `/simulacao/servidor`.
- Where: `cliente/ataques.py`.
- Satisfies: REQ-014 (AC-014.1, AC-014.2, AC-014.3, AC-014.4, AC-014.5, AC-014.6)
- Depends on: T-017
- Reuses: TDD §8 (montagem de cada cenário); ADR-015.
- Done when: os 6 cenários terminam em `BLOQUEADO` (`redirecionar` com `BLOQUEADO — destinatário não confere`); `ler-servidor` não acha o texto-isca em UTF-8 nem Base64 nem `PRIVATE KEY`; `trocar-chave` restaura o pacote original.
- Tests: [e2e] (`AC_014_1`, `AC_014_2`, `AC_014_3`, `AC_014_4`, `AC_014_5`, `AC_014_6`)
- Gate: os testes `AC_014_*` passam em sequência sem sobra de estado.
- Restrições: em `adulterar`, o byte alterado é de `cifrado` DECODIFICADO (altera 1 bit dos bytes e recodifica em Base64 válido); no cabeçalho, troca um valor válido por outro valor válido do mesmo tipo e tamanho. Sem isso o descarte cai em `malformado` e não em `assinatura_invalida`, como o TDD §8 promete. O teste confere o código de descarte `assinatura_invalida` nos dois casos.
- Status: todo

## Fase 7 — Testes (PDF Etapa 8)

### T-019 — `testar.sh`: grupos PKI, transporte, registro e mensagens
- Branch: `etapa-8-testes`; commit `T-019: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Mercúrio
- What: consolidar em `testes/` os grupos PKI, transporte (`s_client` dentro do `ac`, token inválido e cabeçalhos forjados direto no servidor), registro e mensagens; incluir a recriação da PKI do zero no início.
- Where: `testar.sh`, `testes/10_pki.sh`, `testes/20_transporte.sh`, `testes/30_registro.sh`, `testes/40_mensagens.sh`.
- Satisfies: REQ-015 (AC-015.1, AC-015.2, AC-015.3); REQ-018 (AC-018.7)
- Depends on: T-016, T-008
- Reuses: TDD §9 (tabela de grupos).
- Done when: o script recria a AC, registra Alice, Bruno e Eva, troca mensagens nos dois sentidos e cobre todos os ACs e2e das fases 1 a 5; byte alterado e remetente forjado são recusados; a requisição forjada direto ao `servidor` (token inválido, cabeçalhos forjados) sai do contêiner `cliente`, e não do `ac`; há um teste de que `PROXY_TOKEN` não existe no ambiente do `cliente` (garantia do ADR-003); os testes `s_client` rodam no `ac`, e a tarefa confere se o `ac` tem `openssl` e, se algum teste usar `curl`, se o `ac` tem `curl` (senão o teste usa o `cliente` ou a imagem do `ac` ganha `curl`).
- Tests: [e2e]
- Gate: rodar duas vezes seguidas dá o mesmo resultado.
- Status: todo

### T-020 — `testar.sh`: grupo de ataques, ordem e total
- Branch: `etapa-8-testes`; commit `T-020: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Mercúrio
- What: grupo "Ataques" (cenários 1 a 9 com Eva válida, depois `revogar.sh --usuario eva`, depois o 10), geração de `.env` quando faltar e `docker compose up -d` de novo, e saída final `N/M testes aprovados` com código ≠ 0 se algum falhar.
- Where: `testar.sh`, `testes/50_ataques.sh`.
- Satisfies: REQ-015 (AC-015.4, AC-015.5, AC-015.6)
- Depends on: T-018, T-019
- Reuses: TDD §8 (ordem) e §9.
- Done when: `./testar.sh` executa os 10 cenários, cada um exigindo `BLOQUEADO`, e imprime o total.
- Tests: [e2e]
- Gate: com um cenário sabotado de propósito o script sai ≠ 0.
- Status: todo

### T-021 — Suíte pytest completa e varredura estática de bibliotecas
- Branch: `etapa-8-testes`; commit `T-021: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Mercúrio
- What: completar `cliente/tests/` conforme TDD §9 (arquivo de chaves, pacote, envelope, recebimento e ordem, PKI, canonização) e o teste de varredura estática de importações de criptografia.
- Where: `cliente/tests/`, `cliente/tests/test_bibliotecas.py`.
- Satisfies: REQ-015 (AC-015.8); REQ-018 (AC-018.4)
- Depends on: T-016
- Reuses: TDD §9 (`tests/`).
- Done when: `pytest` dentro do `cliente` passa; a varredura reprova qualquer importação de cripto fora de `cryptography` e da biblioteca padrão.
- Tests: [unit] (`AC_015_8`, `AC_018_4`)
- Gate: `pytest` verde; o teste nomeado `AC_015_8` existe.
- Status: todo

## Fase 8 — README, vídeo e entrega (PDF §15 e §16)

### T-022 — README
- Branch: `docs/readme-video`; commit `T-022: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Cometa (depois do código, com comandos do README testados)
- What: `README.md` com instruções para subir e testar, as 4 justificativas da Etapa 5, a limitação de metadados e os limites declarados do TDD §10.
- Where: `README.md`.
- Satisfies: REQ-017 (AC-017.1, AC-017.2, AC-017.3, AC-017.4, AC-017.5, AC-017.6)
- Depends on: T-020, T-021
- Reuses: texto do README do Cofre-AES sobre GCM, nonce e AAD, só como base de redação.
- Done when: o README diz por que a X25519 é efêmera, por que o cabeçalho é AAD e não é cifrado, por que se assina o cifrado e não o texto claro e por que remetente e destinatário entram no `info` da HKDF; declara que proxy e servidor veem remetente, destinatário, horário e tamanho; lista os comandos para subir e testar sem citar a matrícula.
- Tests: —
- Gate: leitura contra o checklist AC-017.1, AC-017.2, AC-017.3, AC-017.4, AC-017.5, AC-017.6; nenhuma matrícula nem segredo no texto.
- Status: todo

### T-023 — Guia do vídeo (`docs/guia-video.md`) a partir do ensaio executado
- Branch: `docs/readme-video`; commit `T-023: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Cometa (depois do código; escreve só com o que a T-027 executou de fato)
- What: `docs/guia-video.md`, guia detalhado para a pessoa gravar. Para cada passo dos 10 blocos: comando, onde roda, quando (pré-condição), como (sintaxe, variáveis, senha), saída esperada, o que narrar e tempo (total entre 10 e 15 min). Inclui a preparação antes de gravar (pré-requisitos no Windows, estado limpo, fonte legível do terminal), o que fazer se algo falhar no meio, a regra de gravar sem montar trechos e o aviso "o que não aparece no vídeo não conta". Nada entra no guia que não esteja no `docs/ensaio-video-log.md`.
- Where: `docs/guia-video.md`.
- Satisfies: REQ-016 (AC-016.1, AC-016.2, AC-016.3, AC-016.4, AC-016.5, AC-016.6, AC-016.7, AC-016.8, AC-016.9, AC-016.10, AC-016.11, AC-016.12, AC-016.13, AC-016.14); REQ-017 (AC-017.7)
- Depends on: T-022, T-027
- Reuses: `docs/ensaio-video-log.md` (T-027), tabela de blocos do TDD §6.2 e do PDF §15.
- Done when: os 10 blocos estão presentes na ordem do PDF, cada ACs AC-016.4, AC-016.5, AC-016.6, AC-016.7, AC-016.8, AC-016.9, AC-016.10, AC-016.11, AC-016.12, AC-016.13 tem seu bloco correspondente, há indicação de onde publicar (YouTube não listado, Drive ou OneDrive com permissão de visualização) e o campo do link fica para a pessoa preencher; a matrícula aparece só como "dizer a matrícula" (o valor não é escrito).
- Tests: —
- Gate: checklist manual dos AC-016.*; sem matrícula no arquivo; todo comando do guia aparece no log da T-027.
- Status: todo

### T-024 — Conferência antes de tornar o repositório público
- Branch: `docs/readme-video`; commit `T-024: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Netuno
- What: antes de tornar o repositório público, varrer árvore e histórico por `PRIVATE KEY`, arquivos `.key`/`.pem` gerados, `.env`, volumes, o PDF do enunciado, itens de "Outras Atividades" e a matrícula; conferir o `.gitignore`, que nenhum Dockerfile copia segredo e que nenhum commit tem coautoria de ferramentas automáticas.
- Where: `docs/conferencia-segredos.md` (resultado, sem expor valores).
- Satisfies: REQ-018 (AC-018.1, AC-018.2, AC-018.3, AC-018.5)
- Depends on: T-028
- Reuses: TDD §9 (verificações manuais).
- Done when: a varredura da árvore e do histórico não encontra chave privada, senha, matrícula, `.env`, volume, PDF nem item de "Outras Atividades"; `git log --all` não traz coautoria de ferramentas automáticas (trailer de coautoria); `git status` e `git ls-files` não listam `.env` nem `volumes/`; `requirements.txt` com versões fixas e imagens `python:3.12-slim` conferidas.
- Tests: —
- Gate: o relatório lista os comandos usados e o resultado "nada encontrado".
- Status: todo

### T-025 — Validação final a partir de um clone limpo
- Branch: `etapa-8-testes`; commit `T-025: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Mercúrio
- What: clonar o repositório em pasta nova, repetir no clone as checagens da T-024 (nenhuma chave, senha, `.env`, volume, PDF ou item de "Outras Atividades" versionado e nenhum commit com coautoria de ferramentas automáticas), gerar o `.env`, rodar `docker compose up -d --build` e `./testar.sh` sem intervenção manual e registrar o resultado; seguir o `docs/guia-video.md` ao pé da letra nesse clone e apontar qualquer divergência (comando que falha, saída diferente da esperada, pré-condição que faltou).
- Where: `docs/validacao-clone-limpo.md` (data, versão do commit, saída resumida de `testar.sh`, divergências do guia).
- Satisfies: REQ-015 (AC-015.7); REQ-001 (AC-001.1)
- Depends on: T-023, T-021
- Reuses: TDD §9 (clone limpo).
- Done when: no clone limpo todos os testes terminam `OK`, o total é `N/N testes aprovados` e o pytest do `cliente` passa; todos os passos do guia foram seguidos ao pé da letra e o relatório lista cada divergência (ou diz "nenhuma"); o relatório informa o commit testado.
- Tests: [e2e] (`AC_015_7`)
- Gate: nenhum passo manual além de gerar o `.env`.
- Status: todo

### T-027 — Ensaio executado do vídeo
- Branch: `docs/readme-video`; commit `T-027: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Mercúrio (em dupla com a Cometa, que acompanha para escrever a T-023)
- What: num ambiente limpo, executar de fato, na ordem, todos os passos dos 10 blocos do PDF §15, e registrar em `docs/ensaio-video-log.md`, para cada comando: ONDE roda (hospedeiro Windows em PowerShell ou Git Bash/WSL, ou dentro de qual contêiner, com `docker compose exec <serviço>`), QUANDO (pré-condição e estado esperado antes), COMO (sintaxe exata, variáveis de ambiente, senha digitada ou por variável) e a saída real resumida, incluindo os erros encontrados e como foram contornados.
- Where: `docs/ensaio-video-log.md` (sem segredos, chaves, senhas nem matrícula).
- Satisfies: infra — base executada do guia do vídeo (REQ-016 é entregue pela T-023).
- Depends on: T-020, T-021
- Reuses: tabela de blocos do TDD §6.2 e do PDF §15; `testar.sh` e `scripts/`.
- Done when: os 10 blocos foram executados em ambiente limpo na ordem do PDF; cada comando do log tem onde, quando, como e saída real; erros e contornos estão registrados; o log não contém segredo nem matrícula.
- Tests: —
- Gate: nenhum comando do log foi inventado ou montado a partir de execuções diferentes.
- Status: todo

### T-028 — Matriz de conformidade com o enunciado
- Branch: `docs/readme-video`; commit `T-028: <resumo>`; merge na `main` só após aprovação do revisor
- Dono: Mercúrio
- What: `docs/conformidade.md`, matriz que para cada item do PDF mostra a evidência (teste ou AC, comando, saída, bloco do vídeo) e o status `OK`, `FALHOU` ou `PENDENTE` com motivo. Itens: critérios de verificação das Etapas 1 a 8; regras de arquitetura da §4; regras do compose da §7; os 10 blocos da §15 e as regras de gravação; os 3 entregáveis da §16 (repositório sem segredos; README com as 4 justificativas e a limitação de metadados; link do vídeo, este PENDENTE para a pessoa); regras da §17 (bibliotecas consolidadas; "o que não aparece no vídeo não conta").
- Where: `docs/conformidade.md`.
- Satisfies: infra — confere cada ponta contra os entregáveis do enunciado (REQ-015 AC-015.7 e REQ-017 são verificados aqui).
- Depends on: T-025
- Reuses: `docs/visao-geral.md` §2.2 a §2.4; `docs/validacao-clone-limpo.md`; saída do `testar.sh`.
- Done when: todo item listado tem evidência e status; nenhum item `FALHOU` sem tarefa de correção aberta; o link do vídeo consta como `PENDENTE` com o motivo "a pessoa publica e informa o link".
- Tests: —
- Gate: cada linha `OK` aponta para uma evidência que pode ser repetida; sem matrícula nem segredo no arquivo.
- Status: todo

---

## Cobertura REQ → tarefas

| REQ | Tarefas |
|---|---|
| REQ-001 | T-001, T-002, T-025 |
| REQ-002 | T-004, T-005 |
| REQ-003 | T-006, T-008, T-014 |
| REQ-004 | T-005, T-006, T-007 |
| REQ-005 | T-009, T-013 |
| REQ-006 | T-009, T-010 |
| REQ-007 | T-011, T-013, T-014 |
| REQ-008 | T-010, T-013, T-014 |
| REQ-009 | T-012, T-015 |
| REQ-010 | T-010, T-015 |
| REQ-011 | T-012, T-016 |
| REQ-012 | T-016 |
| REQ-013 | T-017 |
| REQ-014 | T-017, T-018 |
| REQ-015 | T-002, T-008, T-019, T-020, T-021, T-025 |
| REQ-016 | T-023 |
| REQ-017 | T-022, T-023 |
| REQ-018 | T-001, T-010, T-014, T-021, T-024 |

## Divisão por dono, branch e lotes sequenciais

- **Plutão (DevOps):** T-000, T-001, T-004 a T-009.
- **Netuno (servidor, ataques e conferência final):** T-010, T-017, T-018, T-024.
- **Marte (cliente, `cripto.py`):** T-011 a T-016.
- **Mercúrio (QA):** T-002, T-003, T-019, T-020, T-021, T-025, T-026, T-027, T-028.
- **Cometa (README e vídeo):** T-022, T-023, depois do código e com comandos testados (T-023 só com o que a T-027 executou).
- Branches: `docs/planejamento` (T-000); `etapa-1-docker` (T-001 a T-003); `etapa-2-icp` (T-004 a T-008); `etapa-3-mtls` (T-009, T-010, T-026); `etapa-4-chaves` (T-011 a T-014); `etapa-5-envio` (T-015); `etapa-6-recebimento` (T-016); `etapa-7-ataques` (T-017, T-018); `etapa-8-testes` (T-019 a T-021, T-025); `docs/readme-video` (T-022 a T-024, T-027, T-028).
- Lotes: (0) T-000; (1) T-001 a T-003; (2) T-004 a T-008; (3) T-009, T-010 e T-026 (T-009 só depois de T-007 e T-008, do lote 2; T-026 depois de T-009); (4) T-011 a T-014; (5) T-015 a T-018; (6) T-019 a T-021; (7) T-022 e T-027; depois T-023; depois T-025; depois T-028; por fim T-024 (cadeia sem ciclo: T-027 → T-023 → T-025 → T-028 → T-024). Checkpoint ao fechar T-018 (último P0 de código): rodar `proofs.py`.

## Rastreabilidade

- **Consome:** `prd.md` (REQ-001 a REQ-018, 137 ACs verbatim), `tdd.md` (§4 a §9 e §13), ADR-001 a ADR-015.
- **Emite:** T-000 a T-028 acima, cada uma com os REQ/AC que satisfaz. Todo AC `[unit]`/`[e2e]` tem linha em `## Provas`; os `[manual]` ficam nas T-022 a T-024.
- **Constitution check:** sem constitution no projeto; nada a checar.
- **Próximo passo:** `/analyze` antes de implementar (C-007); depois `proofs.py` no checkpoint e `/eval` ao final. `**Aprovado**: sim (2026-12-01)`, dado pela pessoa.
