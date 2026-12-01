# Convenção de contribuição

## Branches
- `main`: só recebe merge depois da aprovação do revisor.
- `docs/planejamento`: planejamento e especificação.
- Uma branch por etapa do projeto:
  `etapa-1-docker`, `etapa-2-icp`, `etapa-3-mtls`, `etapa-4-chaves`, `etapa-5-envio`,
  `etapa-6-recebimento`, `etapa-7-ataques`, `etapa-8-testes` e `docs/readme-video`.

## Commits
- Um commit por tarefa, com a mensagem `T-xxx: <resumo>`.
- Nunca versionar chaves, senhas, `.env`, volumes, certificados gerados nem LCRs.
  Só o `.env.exemplo` entra; valores reais ficam no `.env` local.
- **Commits não podem ter coautoria de ferramentas automáticas.** Nenhum commit leva trailer
  `Co-Authored-By` de ferramenta ou agente, nem assinatura automática na mensagem ou no autor.
  Um hook local `commit-msg`, fora do Git, recusa essas mensagens.

## Envio (push)
- Enviar só a branch da etapa: `git push origin <branch>`.
- Nunca usar `git push --all` nem `git push --mirror`: o repositório local tem refs internas da
  Aracne (`refs/aracne/...`) que não devem ir para o GitHub.

## Merge
- Integrar na `main` somente depois da aprovação do revisor.
