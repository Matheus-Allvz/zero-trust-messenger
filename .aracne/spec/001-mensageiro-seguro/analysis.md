# Analysis — 001-mensageiro-seguro (gate pré-implementação)

- **Autor:** Júpiter (revisor)
- **Rodadas:**
  - **2ª, cartão C-013, em 2026-12-02: Gate PASS** (este documento).
  - 1ª, cartão C-007, em 2026-12-01: Gate FAIL (resumo na §6).
- **Artefatos lidos:** `prd.md`, `rfc-001.md`, `rfc-002.md`, `adr-001.md` a `adr-016.md`, `tdd.md`, `tasks.md` (T-000 a T-028) e `docs/visao-geral.md` (§1.4, §2.2 a §2.4, como espelho do PDF).
- **Script:** `analyze.py` do Aracne Spec 1.4.0, rodado com `--execute`.
- **Constitution:** não existe.

## 1. Checks mecânicos (`analyze.py --execute`)

| Check | Status | IDs |
|---|---|---|
| REQ tem ≥1 AC | PASS | — |
| AC tem tag `[unit]`/`[e2e]`/`[manual]` | PASS | — |
| AC referencia REQ existente | PASS | — |
| REQ rastreado a ≥1 tarefa | PASS | — |
| AC citado em `Satisfies` de alguma tarefa | PASS | — |
| Tarefa tem os campos obrigatórios | PASS | — |
| Tarefa satisfaz REQ/AC ou `infra` | PASS | — |
| `Depends on` aponta T existente | PASS | — |
| Dependências sem ciclo | PASS | — |
| AC `[unit]`/`[e2e]` com prova em `## Provas` | PASS | — |
| Linhas de `## Provas` no formato | PASS | — |
| AC `[e2e]` com prova e2e | PASS | — |
| RFC `Decide` nomeia REQ existente | PASS | — |
| ADR liga a RFC/REQ válido | PASS | — |
| Sem IDs órfãos | PASS | — |
| ID depreciado não usado como vivo | PASS | — |
| Incerteza aberta no PRD | PASS | Só a D7 ficou aberta, como `[RISCO ACEITO: pessoa, via Maestro, em 2026-12-01]`; não afeta código |
| `**Aprovado**:` válido no `tasks.md` | PASS | `**Aprovado**: sim (2026-12-01)` |

## 2. Checks semânticos

| # | Check | Status | Evidência |
|---|---|---|---|
| S1 | Todo critério de verificação das Etapas 1 a 8 tem tarefa | PASS | Igual à 1ª rodada (tabela 2.1 da C-007, repetida na §6.1) |
| S2 | Todo bloco do vídeo (§15) tem tarefa | PASS | AC-016.4 a 016.13 → T-023 (guia), com base na T-027 (ensaio executado), seguido ao pé da letra na T-025 e conferido na T-028 |
| S3 | Regras da §4 (servidor sem porta externa, raiz só emite a intermediária, chave de usuário não sai do cliente, toda chave privada com senha, servidor sem chave) | PASS | Como na 1ª rodada. O WARN da LCR da raiz foi tratado: TDD §4.3 (l. 98) manda declarar no README e no bloco 3 |
| S4 | §17: só bibliotecas consolidadas | PASS | AC-018.4 com varredura estática (T-021); PRD Q-15 resolvida (RFC-001 P2) |
| S5 | AAD e bytes assinados idênticos nos dois lados | PASS | Tabela 2.2 da 1ª rodada sem mudança (nenhum formato foi alterado nas C-011 e C-012) |
| S6 | Nenhum segredo previsto no repositório | PASS | ADR-015, TDD §4.2, T-001, T-024 e T-025 |
| **S7** | Contrato de remoção igual no TDD, nos ADRs, na T-010 e na T-016 | **PASS (resolvido)** | Ver S7 abaixo |
| S8 | Mapa REQ→componente do TDD cobre todo REQ P0/P1 | PASS | TDD §6.1 |
| S9 | Fora de escopo não construído | PASS | Nenhuma tarefa ativa para itens da §18 |
| S10 | Vazamento de altitude no PRD | WARN aceito | Os parâmetros criptográficos vêm literalmente do PDF; não corrigir |
| S11 | Redação do AC-005.5 alinhada ao ADR-008 | PASS (resolvido) | PRD l. 110: "HTTP 400 do nginx, alerta TLS ou queda da conexão contam como recusa; ADR-008" |
| S12 | Fase 8 nova (T-027 → T-023 → T-025 → T-028 → T-024) | PASS com WARNs | Ver a §3 |
| S13 | Nova divisão de donos | PASS com WARN | Ver a §4 |

### S7 — contrato de remoção (resolvido)

| Artefato | Saída do `GET /mensagens` | Rota de remoção | 201 do `POST` |
|---|---|---|---|
| TDD §4.5 (l. 139–141) e §7.2 (l. 290) | `{armazenamento_id, envelope}` | `DELETE /mensagens/<armazenamento_id>` (hex 32) | `{id, armazenamento_id}` |
| ADR-016 (substitui a ADR-002 e a ADR-013 nesse ponto; a linha de status delas aponta para o 016) | igual | igual | igual |
| RFC-001 4.2 e RFC-002 4.4 | — | `<armazenamento_id>` | — |
| tasks.md T-010 (Restrições, l. 286) | igual | igual | igual |
| tasks.md T-016 (What, l. 377, e Restrições, l. 386) | igual | igual | — |

As menções restantes a `DELETE /mensagens/<id>` estão só no corpo imutável das ADR-002/013 e no contexto da ADR-016, que é histórico superado. Não é divergência.

## 3. Revisão da Fase 8 nova (T-027, T-023, T-025, T-028, T-024)

- **Cadeia:** T-020 e T-021 → **T-027** (ensaio executado, `docs/ensaio-video-log.md`) → **T-023** (guia, depende de T-022 e T-027) → **T-025** (clone limpo e guia ao pé da letra, depende de T-023 e T-021) → **T-028** (matriz de conformidade) → **T-024** (conferência antes de tornar o repositório público). Sem ciclo (o script confirma) e sem perda de AC: REQ-016 → T-023; AC-017.7 → T-023; AC-018.1/2/3/5 → T-024; AC-015.7 → T-025.
- **Qualidade:** boa. A T-027 obriga a executar de fato e registrar onde, quando e como cada comando roda, com a saída real. A T-023 só pode usar o que está no log da T-027 (Gate). A T-025 segue o guia num clone limpo e lista divergências. A T-028 cobre E1 a E8, §4, §7, §15, §16 e §17, com o link do vídeo marcado como PENDENTE para a pessoa. Os artefatos proíbem segredo e matrícula.

WARNs da Fase 8 (não reprovam):

- **W-F8a (ordem da conferência de segredos):** a T-025 manda "repetir no clone as checagens da T-024", mas a T-024 agora roda **depois** (T-025 → T-028 → T-024). A T-025 pode reusar o checklist descrito na T-024, mas não o resultado dela. E a linha "repositório sem segredos" da matriz T-028 fica sem a evidência da T-024, que ainda não rodou. **Sugestão:** a T-028 cita o resultado da T-025 (checagens no clone) para essa linha, e a T-024 fica como a última trava antes de tornar o repositório público. Ou então a T-024 passa a vir antes da T-025.
- **W-F8b (escopo do REQ-016):** a T-023 "satisfaz" AC-016.1 a 016.14, mas esses ACs `[manual]` só se cumprem no vídeo gravado pela pessoa (duração, narração, execução real, publicação). O guia prepara; não entrega. Já é pendência natural da pessoa, e o eval deve marcá-los como "pendente — a pessoa grava", não como feitos pelo guia.
- **W-F8c (dois escritores no mesmo branch):** o lote 7 abre com T-022 (Cometa) e T-027 (Mercúrio) "em paralelo", ambas no branch `docs/readme-video`. A convenção do próprio tasks.md diz "nunca dois escritores no mesmo branch". **Sugestão:** fazer as duas em sequência, ou mover a T-027 para outro branch (por exemplo, `etapa-8-testes`).

## 4. Nova divisão de donos

- **Plutão:** T-000, T-001, T-004 a T-009.
- **Netuno:** T-010, T-017, T-018, T-024.
- **Marte:** T-011 a T-016.
- **Mercúrio:** T-002, T-003, T-019 a T-021, T-025 a T-028.
- **Cometa:** T-022, T-023.
- Conferido nas linhas `- Dono:` de cada tarefa e na seção "Divisão por dono": batem.
- **Coerência:** a T-017/T-018 (ataques) depende da T-016 (Marte) e a T-020 (Mercúrio) depende da T-018. A sequência no lote 5 (T-015 e T-016 com Marte, depois T-017 e T-018 com Netuno) não põe dois escritores juntos no `etapa-7-ataques`. A carga do Mercúrio caiu de 10 para 9 tarefas.
- **WARN W-D1:** Netuno, que escreve o servidor (T-010) e os ataques contra ele (T-017/T-018), também faz a conferência final de segredos (T-024). Isso não fere regra nenhuma, mas a T-024 é a última trava antes de tornar o repositório público. Convém que a revisão dela não seja só por amostragem: o revisor deve rodar de novo os comandos do relatório.

### WARNs residuais de documentação (sem efeito no código)

- **W-R1:** `tasks.md` l. 576 (Rastreabilidade) diz "ADR-001 a ADR-015". Falta a **ADR-016**.
- **W-R2:** `tasks.md` l. 579 (Próximo passo) ainda diz "`/analyze` antes de implementar (C-007)". O gate agora é PASS: o próximo passo é a T-000 e depois `/spec Execute`.
- **W-R3:** índice id→arquivo (ressalva da C-011). Ao apagar pelo `armazenamento_id`, o servidor deve tirar a entrada do índice pelo nome do arquivo, e não pelo id lido do envelope. Vale uma frase nas Restrições da T-010.
- **W-R4:** nada da cadeia de planejamento está commitado (ADR-001 a 016, tdd, tasks, analysis e as mudanças em prd e RFCs). A T-000 resolve.

## 5. Gate

**PASS: pode implementar (`/spec Execute`), começando pela T-000.**

Os WARNs acima não reprovam. Os de maior proveito antes de chegar à Fase 8 são o W-F8a e o W-F8c. O W-R3 vale antes da T-010.

## 6. Histórico — 1ª rodada (C-007, Gate FAIL)

- **FAIL S7:** contrato de remoção divergente (TDD e ADRs com o id do cabeçalho; T-010 e T-016 com `armazenamento_id`). Resolvido pelas C-011 (ADR-016, TDD §4.5/§7.2 e RFCs) e C-012 (T-016 e T-010).
- **FAIL com `--execute`:** `[PRECISA CLAREZA]` no PRD §7 e `**Aprovado**` pendente. Resolvidos pela C-012.
- **WARNs tratados:** LCR da raiz (TDD §4.3), AC-005.5 (PRD l. 110), revisão das T-027 e T-028 (§3 acima).

### 6.1 Etapas do PDF → tarefas (S1, sem mudança)

| Etapa | ACs | Tarefas |
|---|---|---|
| E1 | AC-001.1, 001.6, 001.7 | T-001, T-002, T-025 |
| E2 | AC-003.9, 003.10, 004.1, 004.2 | T-006, T-008 |
| E3 | AC-005.2 a 005.7, 001.7 | T-009, T-026, T-019 |
| E4 | AC-007.7, 007.8, 008.6, 008.5 | T-011, T-014, T-010 |
| E5 | AC-010.7, 010.8, 010.9 | T-015, T-010 |
| E6 | AC-011.9, 011.6, 014.4, 011.10, 011.11 | T-016, T-018 |
| E7 | AC-013.1 a 013.4, 014.1 a 014.6 | T-017, T-018, T-020 |
| E8 | AC-015.1 a 015.8 | T-019, T-020, T-021, T-025 |

## 7. Fechamento

- **Rastreabilidade:** consome REQ-001 a REQ-018 e seus 137 ACs, RFC-001 e RFC-002, ADR-001 a ADR-016, o mapa e os contratos do `tdd.md` e as tarefas T-000 a T-028. Emite este `analysis.md` (2ª rodada) e o gate PASS. Não cria IDs.
- **Constitution check:** sem `constitution.md` no projeto; nada a checar.
- **Próximo passo:** **PASS** → T-000 (commitar o planejamento na `docs/planejamento`, incluindo este arquivo) e depois `/spec Execute` pela ordem dos lotes. Antes da T-010, aplicar o W-R3. Antes da Fase 8, aplicar o W-F8a e o W-F8c.
