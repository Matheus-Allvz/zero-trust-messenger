# PRD 001 — Mensageiro Seguro com Docker

- **Feature:** `001-mensageiro-seguro`
- **Versão:** 1.0.0 · **Data:** 2026-11-30 · **Status:** Rascunho
- **Autor(es):** Vênus (PO) · **Prioridade global:** P0

## 1. O que estamos construindo

Estamos construindo um mensageiro em contêineres Docker, com ICP própria, acesso só por HTTPS com mTLS e mensagens cifradas de ponta a ponta e assinadas, para que o aluno entregue o Projeto Final de Criptografia Aplicada e demonstre, em vídeo, que o servidor (não confiável) não lê nem altera o conteúdo.

**Brownfield (reuso vs novo):** não há código do projeto ainda. Há material de apoio com reuso parcial, registrado em `docs/visao-geral.md` (cartão C-001): o laboratório `trabalho.zip` (configs OpenSSL, scripts de AC e `lab.conf` do nginx) cobre boa parte das Etapas 2 e 3 com ajustes; o padrão "KDF de senha + AES-GCM com AAD" do Cofre-AES serve de referência (reescrito com `cryptography` e scrypt); o Identity-Service é descartado. Os artefatos gerados em `trabalho.zip/saida/` (chaves privadas) **não** são reaproveitados. Todo o restante (compose, servidor, cliente, ataques, testes, README, roteiro) é novo.

**Fonte dos requisitos:** `Projeto Final — Mensageiro Seguro com Docker.pdf` (citado como "§seção" do PDF) e `docs/visao-geral.md`.

## 2. Problema & porquê (JTBD)

**Problema:** no cenário da "Rede Cerrado Saúde" (fictícia, do enunciado) houve três incidentes: laudo enviado ao paciente errado sem prova de autoria; conta de e-mail invadida com meses de dados lidos; resultado alterado sem saber onde. O jurídico exige que nem a nuvem nem a TI leiam o conteúdo (LGPD, art. 5º, II e art. 46). Fonte: PDF §1, p. 1–3.

**Job-to-be-done:** Quando funcionários de saúde trocam laudos e pedidos por um servidor que não é confiável, eu quero que cada mensagem seja protegida do remetente ao destinatário, para provar autoria, detectar adulteração e repetição e impedir que servidor, rede ou ex-funcionária leiam ou forjem conteúdo.

**Hipótese da mudança:** Acreditamos que duas camadas independentes (transporte com mTLS + mensagem com E2EE e assinatura) sobre uma ICP própria bloqueiam os 10 ataques da Eva. Saberemos se todos os cenários de ataque terminam em `BLOQUEADO` e os testes automatizados passam em clone limpo.

**Encaixe estratégico:** é a entrega final individual da disciplina; a avaliação considera vídeo e código, e "o que não aparece no vídeo não conta" (PDF §17).

## 3. Usuários

### Persona: Alice (médica)
- **Contexto:** usuária legítima, envia laudos e pedidos pela CLI do contêiner `cliente`.
- **Dor principal:** laudo ir ao paciente errado e não haver prova de quem enviou.
- **Jornada:** registrar → publicar pacote público → validar pacote de Bruno → enviar mensagem → receber resposta → (se a chave de Bruno mudar) ver alerta e decidir.

### Persona: Bruno (laboratorista)
- **Contexto:** usuário legítimo, destinatário e remetente.
- **Dor principal:** resultado chegar alterado sem saber onde.
- **Jornada:** registrar → publicar pacote → receber mensagem de Alice com as 6 verificações → responder → ver recusa clara se a mensagem for adulterada ou repetida.

### Persona: Eva (funcionária desligada ou invasora)
- **Contexto:** atacante; pode ter certificado válido (depois revogado), controlar o servidor ou a rede.
- **Dor principal (do sistema):** é o adversário que os requisitos precisam derrotar.
- **Jornada:** tenta conectar sem certificado → com AC falsa → publicar como `bruno` → ler envelopes → adulterar → redirecionar → repetir → falsificar → trocar chave → usar certificado revogado; cada tentativa termina bloqueada e registrada.

### Persona: Aluno (dono do projeto, autor do vídeo)
- **Contexto:** implementa, entrega repositório, README e vídeo.
- **Dor principal:** perder nota por item que funciona mas não aparece no vídeo, ou por segredo no repositório.
- **Jornada:** sobe o ambiente limpo → roda testes → grava os 10 blocos do roteiro → entrega repositório sem segredos, README e link do vídeo.

## 4. Requisitos e critérios de aceite

Pesos de avaliação por etapa (PDF §17, reconstruído — ver questão D1): E1 5% · E2 15% · E3 10% · E4 10% · **E5 20%** · E6 15% · E7 10% · E8 5% · Vídeo 10% (soma 100%). Regra: **um item que não aparece no vídeo não conta como entregue** (ver o requisito do vídeo). A prioridade P0/P1/P2 abaixo reflete MoSCoW; o peso §17 é registrado em cada REQ.

### REQ-001 (P0): Ambiente em contêineres com os 4 serviços (Etapa 1 — peso 5%)

**User story:** Como aluno, quero subir `ac`, `servidor`, `proxy` e `cliente` com um comando para ter o ambiente reproduzível.

- `AC-001.1` `[e2e]` — QUANDO o comando de subida do ambiente for executado a partir de clone limpo ENTÃO o sistema DEVE deixar o comando de listagem de serviços mostrando os 4 serviços em execução.
- `AC-001.2` `[e2e]` — O sistema DEVE manter os 4 serviços na rede `mensageiro` SEMPRE QUE a entrega for verificada.
- `AC-001.3` `[e2e]` — O sistema DEVE publicar no hospedeiro somente a porta 8443 do `proxy` SEMPRE QUE a entrega for verificada.
- `AC-001.4` `[e2e]` — O sistema DEVE expor o `servidor` apenas na rede interna (declaração de exposição interna, sem publicação de porta) SEMPRE QUE a entrega for verificada.
- `AC-001.5` `[e2e]` — QUANDO o `proxy` estiver no ar ENTÃO o sistema DEVE resolver o alias `mensageiro.lab` para ele dentro da rede `mensageiro`.
- `AC-001.6` `[e2e]` — QUANDO um comando for executado de dentro do `cliente` ENTÃO o `servidor` DEVE responder pelo nome do serviço.
- `AC-001.7` `[e2e]` — QUANDO se tentar acessar o `servidor` a partir do hospedeiro ENTÃO o acesso DEVE falhar.
- `AC-001.8` `[e2e]` — O sistema DEVE manter o `cliente` em execução contínua para uso por execução de comandos dentro dele SEMPRE QUE a entrega for verificada.
- `AC-001.9` `[e2e]` — O sistema DEVE oferecer volumes nomeados para a AC, o servidor, `dados_alice`, `dados_bruno` e `dados_eva` SEMPRE QUE a entrega for verificada.

### REQ-002 (P0): AC raiz e intermediária (Etapa 2 — peso 15%, parte 1)

**User story:** Como aluno, quero uma ICP com raiz e intermediária para emitir identidades confiáveis mantendo a raiz fora do uso diário.

- `AC-002.1` `[e2e]` — QUANDO a AC for criada ENTÃO o sistema DEVE gerar a raiz com chave ECDSA P-384 autoassinada e validade de 10 anos.
- `AC-002.2` `[e2e]` — O certificado da raiz DEVE conter `basicConstraints` crítico com `CA:TRUE` SEMPRE QUE a entrega for verificada.
- `AC-002.3` `[e2e]` — O certificado da raiz DEVE conter `keyUsage` crítico com `keyCertSign` e `cRLSign` SEMPRE QUE a entrega for verificada.
- `AC-002.4` `[e2e]` — O CN da raiz DEVE seguir o formato `AC Raiz Mensageiro <matrícula>`, com a matrícula lida de configuração fora do Git SEMPRE QUE a entrega for verificada.
- `AC-002.5` `[e2e]` — QUANDO a intermediária for criada ENTÃO o sistema DEVE gerá-la com chave ECDSA P-256 emitida pela raiz, com `CA:TRUE` e `pathlen:0`.
- `AC-002.6` `[e2e]` — O sistema DEVE usar a chave da raiz somente para emitir a intermediária (nenhum script rotineiro a usa depois) SEMPRE QUE a entrega for verificada.
- `AC-002.7` `[e2e]` — O sistema DEVE manter as chaves privadas da raiz e da intermediária protegidas por senha no volume da AC SEMPRE QUE a entrega for verificada.

### REQ-003 (P0): Certificados de servidor e de usuários a partir de CSR (Etapa 2 — parte 2)

**User story:** Como aluno, quero emitir certificados do servidor e de Alice, Bruno e Eva a partir de CSR para que só o CSR saia dos clientes.

- `AC-003.1` `[e2e]` — QUANDO o certificado do servidor for emitido ENTÃO o sistema DEVE emiti-lo pela intermediária a partir de um CSR.
- `AC-003.2` `[e2e]` — O certificado do servidor DEVE ter SAN `DNS:mensageiro.lab` SEMPRE QUE a entrega for verificada.
- `AC-003.3` `[e2e]` — O certificado do servidor DEVE ter `extendedKeyUsage = serverAuth` SEMPRE QUE a entrega for verificada.
- `AC-003.4` `[e2e]` — O certificado do servidor DEVE ter validade de 90 dias SEMPRE QUE a entrega for verificada.
- `AC-003.5` `[e2e]` — Cada certificado de usuário DEVE ter `extendedKeyUsage = clientAuth` SEMPRE QUE a entrega for verificada.
- `AC-003.6` `[e2e]` — Cada certificado de usuário DEVE ter como CN o identificador do usuário SEMPRE QUE a entrega for verificada.
- `AC-003.7` `[e2e]` — Cada certificado de usuário DEVE ter o e-mail do usuário no SAN SEMPRE QUE a entrega for verificada.
- `AC-003.8` `[e2e]` — QUANDO um usuário se registrar ENTÃO o par de chaves do certificado DEVE ser gerado dentro do contêiner `cliente` e somente o CSR DEVE ser enviado à AC.
- `AC-003.9` `[e2e]` — QUANDO `openssl verify -CAfile raiz.pem -untrusted intermediaria.pem <cert>` for executado para o servidor e para cada usuário ENTÃO o resultado DEVE ser OK.
- `AC-003.10` `[e2e]` — QUANDO `openssl x509 -text` for executado sobre um certificado emitido ENTÃO a saída DEVE mostrar as extensões especificadas.

### REQ-004 (P0): Recusa de CSR inválido e revogação com LCR (Etapa 2 — parte 3)

**User story:** Como operador da AC, quero recusar CSR ilegítimo e revogar por número de série para cortar o acesso de quem saiu.

- `AC-004.1` `[e2e]` — QUANDO a emissão receber um CSR com assinatura inválida ENTÃO o sistema DEVE recusá-lo.
- `AC-004.2` `[e2e]` — QUANDO a emissão receber um CSR que peça `CA:TRUE` ENTÃO o sistema DEVE recusá-lo.
- `AC-004.3` `[e2e]` — O sistema DEVE manter uma base dos certificados emitidos SEMPRE QUE a entrega for verificada.
- `AC-004.4` `[e2e]` — QUANDO a revogação receber o número de série de um certificado emitido ENTÃO o sistema DEVE marcá-lo como revogado e gerar nova LCR.
- `AC-004.5` `[e2e]` — A LCR DEVE incluir as listas da raiz e da intermediária SEMPRE QUE a entrega for verificada.

### REQ-005 (P0): HTTPS TLS 1.3 com mTLS no proxy (Etapa 3 — peso 10%, parte 1)

**User story:** Como aluno, quero que só quem tem certificado da ICP chegue ao servidor para que senha vazada não baste.

- `AC-005.1` `[e2e]` — O `proxy` DEVE escutar HTTPS na porta 8443 com o certificado do servidor e a cadeia da intermediária SEMPRE QUE a entrega for verificada.
- `AC-005.2` `[e2e]` — QUANDO `openssl s_client -connect mensageiro.lab:8443` for executado ENTÃO a saída DEVE mostrar TLS 1.3.
- `AC-005.3` `[e2e]` — QUANDO `openssl s_client -connect mensageiro.lab:8443` for executado ENTÃO a saída DEVE mostrar cadeia de três níveis.
- `AC-005.4` `[e2e]` — QUANDO um cliente tentar conectar usando versão de TLS inferior a 1.3 ENTÃO o `proxy` DEVE recusar.
- `AC-005.5` `[e2e]` — QUANDO uma requisição chegar sem certificado de cliente ENTÃO o `proxy` DEVE recusá-la (HTTP 400 do nginx, alerta TLS ou queda da conexão contam como recusa; ADR-008).
- `AC-005.6` `[e2e]` — QUANDO uma requisição chegar com certificado emitido por outra AC ENTÃO o `proxy` DEVE recusá-la.
- `AC-005.7` `[e2e]` — QUANDO uma requisição chegar com o certificado de Alice ENTÃO o `proxy` DEVE aceitá-la.
- `AC-005.8` `[e2e]` — QUANDO o certificado do cliente constar na LCR (raiz ou intermediária) ENTÃO o `proxy` DEVE recusar a conexão.
- `AC-005.9` `[e2e]` — QUANDO o cliente conectar ENTÃO ele DEVE confiar somente na raiz do projeto e apresentar o certificado do usuário.

### REQ-006 (P0): Identidade repassada ao servidor (Etapa 3 — parte 2)

**User story:** Como aluno, quero que o servidor aja só sobre a identidade validada pelo proxy.

- `AC-006.1` `[e2e]` — QUANDO o `proxy` repassar uma requisição ENTÃO ele DEVE enviar ao `servidor` o resultado da verificação, o DN e o número de série do certificado do cliente.
- `AC-006.2` `[e2e]` — QUANDO uma requisição chegar ao `servidor` com resultado de verificação diferente de `SUCCESS` ENTÃO o `servidor` DEVE recusá-la.
- `AC-006.3` `[e2e]` — QUANDO uma requisição chegar ao `servidor` sem o cabeçalho de verificação ENTÃO o `servidor` DEVE recusá-la.

### REQ-007 (P0): Registro e arquivo de chaves cifrado (Etapa 4 — peso 10%, parte 1)

**User story:** Como usuário, quero que minhas chaves privadas fiquem num arquivo cifrado por senha para que o furto do disco não as entregue.

- `AC-007.1` `[e2e]` — QUANDO `mensageiro.py registrar <usuario>` for executado ENTÃO o sistema DEVE gerar um par P-256 (certificado/mTLS), um Ed25519 (assinatura) e um X25519 (troca de chaves).
- `AC-007.2` `[e2e]` — O sistema DEVE gravar as três chaves privadas em um único arquivo SEMPRE QUE a entrega for verificada.
- `AC-007.3` `[unit]` — O arquivo de chaves DEVE ser cifrado com AES-256-GCM SEMPRE QUE a entrega for verificada.
- `AC-007.4` `[unit]` — A chave de cifragem DEVE ser derivada da senha por scrypt com n=2^15, r=8, p=1 SEMPRE QUE a entrega for verificada.
- `AC-007.5` `[unit]` — O sal do scrypt DEVE ter 16 bytes aleatórios SEMPRE QUE a entrega for verificada.
- `AC-007.6` `[unit]` — O identificador do usuário DEVE entrar como AAD da cifragem do arquivo SEMPRE QUE a entrega for verificada.
- `AC-007.7` `[e2e]` — QUANDO o arquivo de chaves for inspecionado ENTÃO ele NÃO DEVE conter trecho legível.
- `AC-007.8` `[unit]` — QUANDO a senha estiver errada ENTÃO o sistema DEVE exibir erro claro sem revelar se o arquivo existe nem qual parte falhou.
- `AC-007.9` `[e2e]` — O sistema DEVE manter toda chave privada gravada em disco protegida por senha (exceção em aberto: chave do servidor, ver D3) SEMPRE QUE a entrega for verificada.

### REQ-008 (P0): Pacote público assinado e publicação (Etapa 4 — parte 2)

**User story:** Como usuário, quero publicar um pacote público autenticado para que outros validem minhas chaves.

- `AC-008.1` `[unit]` — O pacote público DEVE conter identificador, Ed25519 pública, X25519 pública, certificado PEM e data de publicação SEMPRE QUE a entrega for verificada.
- `AC-008.2` `[unit]` — O pacote DEVE ser assinado com Ed25519 SEMPRE QUE a entrega for verificada.
- `AC-008.3` `[unit]` — A chave Ed25519 DEVE estar vinculada criptograficamente ao certificado do usuário SEMPRE QUE a entrega for verificada.
- `AC-008.4` `[e2e]` — QUANDO o CN do certificado do mTLS coincidir com o identificador do pacote ENTÃO o `servidor` DEVE aceitar a publicação.
- `AC-008.5` `[e2e]` — QUANDO o CN do certificado do mTLS diferir do identificador do pacote (Eva publicando como `bruno`) ENTÃO o `servidor` DEVE recusar a publicação.
- `AC-008.6` `[e2e]` — QUANDO o diretório for consultado depois do registro de Alice e Bruno ENTÃO ele DEVE listar Alice e Bruno.

### REQ-009 (P0): Validação do destinatário e fixação de chaves antes do envio (Etapa 5 — peso 20%, parte 1)

**User story:** Como Alice, quero validar o pacote de Bruno e fixar suas chaves para detectar substituição.

- `AC-009.1` `[e2e]` — QUANDO o pacote do destinatário não tiver cadeia válida até a raiz ENTÃO o cliente DEVE interromper o envio.
- `AC-009.2` `[e2e]` — QUANDO o certificado do destinatário estiver fora da validade ENTÃO o cliente DEVE interromper o envio.
- `AC-009.3` `[e2e]` — QUANDO o certificado do destinatário constar na LCR ENTÃO o cliente DEVE interromper o envio.
- `AC-009.4` `[unit]` — QUANDO a assinatura do pacote for inválida ENTÃO o cliente DEVE interromper o envio.
- `AC-009.5` `[unit]` — QUANDO o vínculo Ed25519↔certificado for inválido ENTÃO o cliente DEVE interromper o envio.
- `AC-009.6` `[e2e]` — QUANDO o cliente vir um destinatário pela primeira vez ENTÃO ele DEVE gravar o SHA-256 das chaves públicas dele.
- `AC-009.7` `[e2e]` — QUANDO as chaves públicas de um destinatário já fixado mudarem ENTÃO o cliente DEVE alertar e exigir confirmação explícita antes de enviar.

### REQ-010 (P0): Envelope E2EE (Etapa 5 — parte 2)

**User story:** Como Alice, quero enviar mensagens cifradas e assinadas para que o servidor não as leia nem altere.

- `AC-010.1` `[unit]` — A cada mensagem o cliente DEVE gerar um novo par X25519 efêmero e descartá-lo após o envio SEMPRE QUE a entrega for verificada.
- `AC-010.2` `[unit]` — O cliente DEVE derivar a chave da mensagem por HKDF-SHA256 com sal aleatório de 16 B, saída de 32 B e `info` contendo protocolo, remetente e destinatário SEMPRE QUE a entrega for verificada.
- `AC-010.3` `[unit]` — O cabeçalho DEVE conter versão, remetente, destinatário, id de 16 B aleatórios, carimbo de tempo, efêmera pública e sal SEMPRE QUE a entrega for verificada.
- `AC-010.4` `[unit]` — O cliente DEVE cifrar com AES-256-GCM, nonce aleatório de 12 B e o cabeçalho serializado como AAD SEMPRE QUE a entrega for verificada.
- `AC-010.5` `[unit]` — O cliente DEVE assinar com Ed25519 o conjunto `cabeçalho || nonce || cifrado` SEMPRE QUE a entrega for verificada.
- `AC-010.6` `[unit]` — O envelope DEVE ter os campos `cabecalho`, `nonce`, `cifrado` e `assinatura`, com binários em Base64 SEMPRE QUE a entrega for verificada.
- `AC-010.7` `[e2e]` — QUANDO o envelope armazenado no servidor for inspecionado ENTÃO ele NÃO DEVE conter o texto da mensagem.
- `AC-010.8` `[unit]` — QUANDO o mesmo texto for enviado duas vezes ENTÃO o sistema DEVE gerar envelopes completamente diferentes.
- `AC-010.9` `[e2e]` — QUANDO o remetente do cabeçalho diferir do certificado do mTLS ENTÃO o `servidor` DEVE recusar o envelope.
- `AC-010.10` `[e2e]` — QUANDO o envelope for aceito ENTÃO o `servidor` DEVE gravá-lo na caixa de entrada do destinatário.

### REQ-011 (P0): Recebimento com as 6 verificações em ordem (Etapa 6 — peso 15%, parte 1)

**User story:** Como Bruno, quero que a mensagem só apareça se passar por todas as verificações.

- `AC-011.1` `[unit]` — O cliente DEVE executar as verificações na ordem 1 a 6 definida na Etapa 6 SEMPRE QUE a entrega for verificada.
- `AC-011.2` `[unit]` — QUANDO o destinatário do cabeçalho não for o próprio usuário ENTÃO o cliente DEVE descartar a mensagem.
- `AC-011.3` `[e2e]` — QUANDO o pacote do remetente for inválido (cadeia, validade, LCR ou chave fixada) ENTÃO o cliente DEVE descartar a mensagem.
- `AC-011.4` `[unit]` — QUANDO a assinatura Ed25519 não conferir ENTÃO o cliente DEVE descartar a mensagem.
- `AC-011.5` `[unit]` — QUANDO o carimbo de tempo estiver fora da janela configurada ENTÃO o cliente DEVE descartar a mensagem.
- `AC-011.6` `[unit]` — QUANDO o id da mensagem já constar no registro local ENTÃO o cliente DEVE descartá-la como repetida.
- `AC-011.7` `[unit]` — QUANDO a decifragem AES-GCM com o cabeçalho como AAD falhar ENTÃO o cliente DEVE descartar a mensagem.
- `AC-011.8` `[unit]` — O cliente DEVE verificar a assinatura antes de decifrar SEMPRE QUE a entrega for verificada.
- `AC-011.9` `[e2e]` — QUANDO a mensagem passar nas 6 verificações ENTÃO Bruno DEVE ver o texto de Alice.
- `AC-011.10` `[e2e]` — QUANDO 1 byte do envelope for alterado ENTÃO o cliente DEVE recusar a mensagem.
- `AC-011.11` `[e2e]` — QUANDO Eva tentar decifrar mensagem destinada a Bruno ENTÃO ela NÃO DEVE conseguir.

### REQ-012 (P1): Erros úteis, log técnico e higiene de chaves no recebimento (Etapa 6 — parte 2)

**User story:** Como usuário, quero erros claros e detalhes técnicos só em log.

- `AC-012.1` `[unit]` — QUANDO uma mensagem for descartada ENTÃO o cliente DEVE exibir o motivo em termos úteis (por exemplo "assinatura inválida", "mensagem repetida").
- `AC-012.2` `[e2e]` — QUANDO uma mensagem for descartada ENTÃO o cliente DEVE registrar os detalhes técnicos em log.
- `AC-012.3` `[unit]` — QUANDO uma mensagem for decifrada ENTÃO o cliente DEVE apagar da memória a chave derivada.
- `AC-012.4` `[e2e]` — QUANDO o cliente guardar mensagens decifradas localmente ENTÃO ele DEVE guardá-las só em arquivo cifrado (comportamento condicional a opção em aberto, ver D9/Q-09).

### REQ-013 (P0): Ataques de Eva — cenários de transporte e publicação (Etapa 7 — peso 10%, parte 1)

**User story:** Como aluno, quero demonstrar cada ataque de rede/identidade e seu bloqueio.

- `AC-013.1` `[e2e]` — QUANDO `mensageiro.py atacar sem-certificado` for executado ENTÃO o proxy DEVE recusar (HTTP 400 do nginx, alerta TLS ou queda da conexão contam como recusa; ADR-008) e o comando DEVE imprimir uma linha `[ataque sem-certificado] BLOQUEADO — <motivo>`.
- `AC-013.2` `[e2e]` — QUANDO `atacar ac-falsa` for executado ENTÃO o proxy DEVE recusar (HTTP 400 do nginx, alerta TLS ou queda da conexão contam como recusa; ADR-008) e o comando DEVE imprimir linha `BLOQUEADO`.
- `AC-013.3` `[e2e]` — QUANDO `atacar publicar-como-bruno` for executado ENTÃO o servidor DEVE recusar e o comando DEVE imprimir linha `BLOQUEADO`.
- `AC-013.4` `[e2e]` — QUANDO `atacar revogado` for executado depois da revogação do certificado de Eva ENTÃO o proxy DEVE recusar pela LCR (HTTP 400 do nginx, alerta TLS ou queda da conexão contam como recusa; ADR-008) e o comando DEVE imprimir linha `BLOQUEADO`.

### REQ-014 (P0): Ataques de Eva — cenários de mensagem (Etapa 7 — parte 2)

**User story:** Como aluno, quero demonstrar cada ataque ao conteúdo e o mecanismo que o bloqueia.

- `AC-014.1` `[e2e]` — QUANDO `atacar ler-servidor` for executado (com acesso ao volume do servidor) ENTÃO o comando DEVE constatar que nenhum texto legível existe e imprimir linha `BLOQUEADO`.
- `AC-014.2` `[e2e]` — QUANDO `atacar adulterar` for executado ENTÃO o destinatário DEVE recusar e o comando DEVE imprimir linha `BLOQUEADO`.
- `AC-014.3` `[e2e]` — QUANDO `atacar redirecionar` for executado ENTÃO o destinatário DEVE recusar e o comando DEVE imprimir linha `BLOQUEADO — destinatário não confere`.
- `AC-014.4` `[e2e]` — QUANDO `atacar repetir` for executado ENTÃO o destinatário DEVE recusar como repetido e o comando DEVE imprimir linha `BLOQUEADO`.
- `AC-014.5` `[e2e]` — QUANDO `atacar falsificar` for executado ENTÃO o destinatário DEVE recusar por assinatura inválida e o comando DEVE imprimir linha `BLOQUEADO`.
- `AC-014.6` `[e2e]` — QUANDO `atacar trocar-chave` for executado ENTÃO o cliente de Alice DEVE alertar chave alterada e o comando DEVE imprimir linha `BLOQUEADO`.
- `AC-014.7` `[e2e]` — QUANDO `atacar` receber nome de cenário desconhecido ENTÃO o comando DEVE listar os 10 cenários válidos.

### REQ-015 (P0): Testes automatizados (Etapa 8 — peso 5%)

**User story:** Como aluno, quero um teste ponta a ponta sem intervenção manual.

- `AC-015.1` `[e2e]` — QUANDO o script de testes for executado com os contêineres no ar ENTÃO ele DEVE recriar a AC do zero.
- `AC-015.2` `[e2e]` — QUANDO o script de testes for executado ENTÃO ele DEVE registrar Alice, Bruno e Eva.
- `AC-015.3` `[e2e]` — QUANDO o script de testes for executado ENTÃO ele DEVE trocar mensagens nos dois sentidos.
- `AC-015.4` `[e2e]` — QUANDO o script de testes for executado ENTÃO ele DEVE executar os 10 cenários da Etapa 7.
- `AC-015.5` `[e2e]` — QUANDO um teste terminar ENTÃO o script DEVE imprimir `OK` ou `FALHOU` para ele.
- `AC-015.6` `[e2e]` — QUANDO o script terminar ENTÃO ele DEVE imprimir o total de testes aprovados.
- `AC-015.7` `[e2e]` — QUANDO o comando de subida com build do ambiente e o script de testes forem executados a partir de clone limpo ENTÃO o sistema DEVE aprovar todos os testes sem intervenção manual.
- `AC-015.8` `[unit]` — O repositório DEVE ter testes unitários das funções criptográficas do cliente (recomendação do PDF, §14) SEMPRE QUE a entrega for verificada.

### REQ-016 (P0): Vídeo de demonstração com os 10 blocos (peso 10%)

**User story:** Como aluno, quero um vídeo que prove todos os itens, pois o que não aparece nele não conta.

- `AC-016.1` `[manual]` — O vídeo DEVE ter duração entre 10 e 15 minutos SEMPRE QUE a entrega for verificada.
- `AC-016.2` `[manual]` — O vídeo DEVE ser captura de tela com narração e terminal em fonte legível SEMPRE QUE a entrega for verificada.
- `AC-016.3` `[manual]` — O vídeo DEVE mostrar comandos executados de fato, sem montar trechos de execuções diferentes, SEMPRE QUE a entrega for verificada.
- `AC-016.4` `[manual]` — O bloco 1 (≤ 1 min) DEVE mostrar nome, matrícula e arquitetura com o arquivo de composição dos serviços SEMPRE QUE a entrega for verificada.
- `AC-016.5` `[manual]` — O bloco 2 DEVE mostrar o comando de subida com build a partir de estado limpo e a listagem de serviços SEMPRE QUE a entrega for verificada.
- `AC-016.6` `[manual]` — O bloco 3 DEVE mostrar a criação da raiz e da intermediária e `openssl x509 -text` de um certificado de usuário SEMPRE QUE a entrega for verificada.
- `AC-016.7` `[manual]` — O bloco 4 DEVE mostrar acesso sem certificado (recusado), com certificado (aceito) e a versão do TLS SEMPRE QUE a entrega for verificada.
- `AC-016.8` `[manual]` — O bloco 5 DEVE mostrar o registro de Alice e Bruno e o arquivo de chaves cifrado SEMPRE QUE a entrega for verificada.
- `AC-016.9` `[manual]` — O bloco 6 DEVE mostrar Alice→Bruno, o envelope no servidor sem o texto, Bruno lendo e Bruno respondendo SEMPRE QUE a entrega for verificada.
- `AC-016.10` `[manual]` — O bloco 7 DEVE mostrar todos os cenários da Etapa 7 com o mecanismo de cada bloqueio comentado SEMPRE QUE a entrega for verificada.
- `AC-016.11` `[manual]` — O bloco 8 DEVE mostrar a revogação de Eva e a nova tentativa de conexão SEMPRE QUE a entrega for verificada.
- `AC-016.12` `[manual]` — O bloco 9 DEVE mostrar a execução completa do script de testes SEMPRE QUE a entrega for verificada.
- `AC-016.13` `[manual]` — O bloco 10 DEVE mostrar as funções de envio e de recebimento em `cripto.py`, comentadas SEMPRE QUE a entrega for verificada.
- `AC-016.14` `[manual]` — O vídeo DEVE ficar em YouTube não listado, Google Drive ou OneDrive, com permissão de visualização SEMPRE QUE a entrega for verificada.

### REQ-017 (P0): README e entrega do repositório

**User story:** Como avaliador, quero README e repositório que me deixem subir, testar e entender as escolhas.

- `AC-017.1` `[manual]` — O README DEVE ter instruções para subir e testar o ambiente SEMPRE QUE a entrega for verificada.
- `AC-017.2` `[manual]` — O README DEVE justificar por que a X25519 é efêmera SEMPRE QUE a entrega for verificada.
- `AC-017.3` `[manual]` — O README DEVE justificar por que o cabeçalho vai como AAD e não é cifrado SEMPRE QUE a entrega for verificada.
- `AC-017.4` `[manual]` — O README DEVE justificar por que se assina o cifrado e não o texto claro SEMPRE QUE a entrega for verificada.
- `AC-017.5` `[manual]` — O README DEVE justificar por que remetente e destinatário entram no `info` da HKDF SEMPRE QUE a entrega for verificada.
- `AC-017.6` `[manual]` — O README DEVE declarar que proxy e servidor continuam vendo remetente, destinatário, horário e tamanho (limitação de metadados) SEMPRE QUE a entrega for verificada.
- `AC-017.7` `[manual]` — A entrega DEVE incluir link do vídeo com permissão de visualização SEMPRE QUE a entrega for verificada.

### REQ-018 (P0): Restrições transversais de segurança e entrega

**User story:** Como aluno, quero que nada sensível vá ao repositório e que só cripto consolidada seja usada.

- `AC-018.1` `[manual]` — O repositório NÃO DEVE conter chave privada, senha, matrícula nem volume de dados (verificação por varredura do repositório) SEMPRE QUE a entrega for verificada.
- `AC-018.2` `[manual]` — Nenhum documento versionado DEVE conter a matrícula do aluno; ela DEVE ficar em `.env` fora do Git (que DEVE estar no `.gitignore`) SEMPRE QUE a entrega for verificada.
- `AC-018.3` `[manual]` — Nenhuma chave nem senha DEVE ser copiada para dentro de imagem de contêiner SEMPRE QUE a entrega for verificada.
- `AC-018.4` `[unit]` — Toda operação criptográfica DEVE usar biblioteca consolidada (`cryptography`, OpenSSL); nenhum algoritmo implementado à mão SEMPRE QUE a entrega for verificada.
- `AC-018.5` `[manual]` — O sistema DEVE construir as imagens Python a partir de `python:3.12-slim` com versões fixadas em `requirements.txt` SEMPRE QUE a entrega for verificada.
- `AC-018.6` `[e2e]` — O servidor DEVE guardar apenas dados públicos ou cifrados (nenhuma chave capaz de decifrar ou assinar) SEMPRE QUE a entrega for verificada.
- `AC-018.7` `[e2e]` — Nenhuma chave privada de usuário DEVE sair do contêiner ou volume do cliente SEMPRE QUE a entrega for verificada.

### Mapa REQ → AC

| REQ | ACs | Status |
|-----|-----|--------|
| REQ-001 | AC-001.1 a AC-001.9 | Pendente |
| REQ-002 | AC-002.1 a AC-002.7 | Pendente |
| REQ-003 | AC-003.1 a AC-003.10 | Pendente |
| REQ-004 | AC-004.1 a AC-004.5 | Pendente |
| REQ-005 | AC-005.1 a AC-005.9 | Pendente |
| REQ-006 | AC-006.1 a AC-006.3 | Pendente |
| REQ-007 | AC-007.1 a AC-007.9 | Pendente |
| REQ-008 | AC-008.1 a AC-008.6 | Pendente |
| REQ-009 | AC-009.1 a AC-009.7 | Pendente |
| REQ-010 | AC-010.1 a AC-010.10 | Pendente |
| REQ-011 | AC-011.1 a AC-011.11 | Pendente |
| REQ-012 | AC-012.1 a AC-012.4 | Pendente |
| REQ-013 | AC-013.1 a AC-013.4 | Pendente |
| REQ-014 | AC-014.1 a AC-014.7 | Pendente |
| REQ-015 | AC-015.1 a AC-015.8 | Pendente |
| REQ-016 | AC-016.1 a AC-016.14 | Pendente |
| REQ-017 | AC-017.1 a AC-017.7 | Pendente |
| REQ-018 | AC-018.1 a AC-018.7 | Pendente |

## 5. Métricas de sucesso

Projeto acadêmico sem telemetria de produto: as métricas são resultados de execução, marcadas `[PREMISSA]` (qualitativas/acadêmicas, sem baseline de mercado).

- **Aprovação dos testes automatizados:** 100% dos testes `OK` em clone limpo `[PREMISSA]`
  - Evento: `testes_resumo` (aprovados, total) impresso ao fim do script de testes
  - Baseline: 0 (nada implementado)
  - Ligada à hipótese: "testes automatizados passam em clone limpo"
- **Ataques bloqueados:** 10 de 10 cenários terminam em `BLOQUEADO` `[PREMISSA]`
  - Evento: `ataque_resultado` (cenario, bloqueado)
  - Baseline: 0
  - Ligada à hipótese: "todos os cenários terminam em BLOQUEADO"
- **Cobertura do vídeo:** 10 de 10 blocos do roteiro presentes, duração entre 10 e 15 min `[PREMISSA]`
  - Evento: `video_revisado` (blocos_presentes, duracao_min), conferido pelo aluno antes da entrega
  - Baseline: 0
  - Ligada à hipótese: "o que não aparece no vídeo não conta"
- **Nota estimada pelos pesos §17:** soma dos pesos das etapas com todos os ACs P0 aprovados e presentes no vídeo `[PREMISSA]`; meta 100 pontos.
  - Evento: `etapa_entregue` (etapa, peso, no_video)
  - Baseline: 0

## 6. Fora de escopo

- **NÃO** implementaremos as extensões opcionais da §18 (grupos, OCSP, ratchet estilo Signal, interface web, anexos) — sem acréscimo de nota.
- **NÃO** esconderemos metadados do servidor — a limitação é documentada no README, não resolvida.
- **NÃO** usaremos o código do Identity-Service nem o do Cofre-AES literalmente; só o padrão conceitual do Cofre-AES, reescrito.
- **NÃO** reaproveitaremos artefatos gerados (`saida/`, chaves) do `trabalho.zip`; a AC é recriada do zero.
- **NÃO** trataremos de produção real (alta disponibilidade, escala, deploy em nuvem) — é laboratório local em Docker.
- **NÃO** implementaremos mensagens em grupo, múltiplos dispositivos nem recuperação de senha de usuário.

## 7. Riscos & questões em aberto

As decisões técnicas abaixo não são tomadas neste PRD: foram levadas ao Arquiteto (lista 2.5 e D2, D3, D9 de `docs/visao-geral.md`) e agora estão resolvidas nos ADRs e RFCs indicados. Só a D7 (prazo e forma de entrega) segue em aberto.

| Item | Tipo | Dono | Marcador |
|------|------|------|----------|
| D1 — Tabelas do PDF (p. 2–3, 15–16, 18) lidas por extração de texto; conferir visualmente pesos, exigências e cenários | Questão | A pessoa (dono) | Resolvida — a pessoa conferiu as tabelas e não apontou correção; R1–R13, os 10 cenários e os pesos da §17 valem como estão |
| D2 — "Recusado (HTTP 400)" na E3 vs "conexão recusada" na E7: um 400 após o handshake conta como recusa? | Questão | Professor ou dono (impacta AC-005.5, AC-013.1, AC-013.2, AC-013.4) | Resolvida: ADR-008 — erro/alerta TLS, queda de conexão ou HTTP 400 do nginx contam como recusa |
| D3 — "Toda chave privada em disco com senha" vale para a chave do certificado do servidor no volume do proxy? | Questão | Dono ou professor; Arquiteto desenha (impacta AC-007.9) | Resolvida: ADR-004 — a chave do servidor é gerada no proxy e cifrada com senha |
| D9 — Registro local de ids recebidos e arquivo de chaves fixadas precisam ser cifrados? | Questão | Dono; Arquiteto desenha (impacta AC-011.6, AC-009.6, AC-012.4) | Resolvida: ADR-012 — estado local cifrado |
| D7 — Prazo e forma de entrega (Moodle, e-mail) não constam do PDF | Questão | Dono | [RISCO ACEITO: pessoa, via Maestro, em 2026-12-01] segue em aberto; não bloqueia o desenvolvimento |
| Q-01 — AC em scripts OpenSSL ou em Python `cryptography` (PDF §3) | Decisão técnica | Arquiteto | Resolvida: ADR-001 — scripts OpenSSL |
| Q-02 — Flask ou FastAPI; qual banco do servidor | Decisão técnica | Arquiteto | Resolvida: ADR-002 — Flask + gunicorn, arquivos JSON (contrato de remoção ajustado pelo ADR-016) |
| Q-03 — Onde gerar a chave do servidor (`proxy` ou `ac` + volume) | Decisão técnica | Arquiteto | Resolvida: ADR-004 |
| Q-04 — Adaptar a estrutura de pastas sugerida (§5) | Decisão técnica | Arquiteto | Resolvida: ADR-015 |
| Q-05 — `testar.sh` ou `testes.py`; uso de pytest | Decisão técnica | Arquiteto | Resolvida: ADR-014 — `testar.sh` no hospedeiro e pytest no cliente |
| Q-06 — Forma de vincular Ed25519 ao certificado; formato exato do pacote e do envelope e serialização canônica do cabeçalho (AAD e assinatura) | Decisão técnica | Arquiteto | Resolvida: ADR-010 (vínculo) e ADR-011 (formatos e JSON canônico) |
| Q-07 — Janela de tempo do carimbo (exemplo do PDF: +5 min / −7 dias) | Decisão técnica | Arquiteto | Resolvida: ADR-013 — +5 min / −7 dias |
| Q-08 — Confirmar recebimento e apagar o envelope no servidor (opcional no PDF) | Decisão de escopo | Arquiteto | Resolvida: ADR-013 (remoção após processar) e ADR-016 (remoção pelo `armazenamento_id`) |
| Q-09 — Guardar mensagens decifradas localmente (opcional; se guardar, só cifradas) | Decisão de escopo | Arquiteto | Resolvida: ADR-012 |
| Q-10 — Identificadores dos usuários (CN) e domínio dos e-mails no SAN (D4) | Decisão | Dono | Resolvida: ADR-009 — `alice`, `bruno`, `eva`, e-mail em `cerradosaude.lab` |
| Q-11 — Como o CSR vai do cliente à AC e o certificado volta (volume compartilhado, `docker compose cp`, endpoint) | Decisão técnica | Arquiteto | Resolvida: ADR-005 — via hospedeiro com `docker compose exec -T` |
| Q-12 — Como o cliente obtém a LCR e como o proxy a recarrega após revogar; LCR vencida | Decisão técnica | Arquiteto | Resolvida: ADR-006 |
| Q-13 — Como apresentar a chave P-256 ao TLS do cliente sem violar "toda chave em disco com senha" | Risco técnico | Arquiteto | Resolvida: ADR-007 — PKCS#8 cifrado na tmpfs |
| Q-14 — Matrícula no CN da raiz: usar a do `aluno.env` do zip (D5) | Questão | Dono | Resolvida: a pessoa autorizou; a matrícula vai só no `.env` fora do Git (RFC-002 P5, ADR-009, AC-018.2) |
| Q-15 — Outras bibliotecas "consolidadas" além de `cryptography`/OpenSSL (D6) | Questão | Professor | Resolvida: RFC-001 P2 — só `cryptography` e OpenSSL fazem criptografia (não há ADR próprio; a restrição está no REQ-018, AC-018.4) |
| Risco — Itens que funcionam mas não aparecem no vídeo perdem nota | Risco | Aluno | [PREMISSA] mitigado pelo roteiro de 10 blocos (REQ-016) |

---

## 8. Prontidão para eval

Critérios que serão pontuados (peso por prioridade: P0=3, P1=2, P2=0). IDs **congelados** nesta versão do PRD.

**P0**
- REQ-001: AC-001.1 a AC-001.9 [e2e] — compose, rede, porta 8443, alias, volumes
- REQ-002: AC-002.1 a AC-002.7 [e2e] — raiz P-384, intermediária P-256, chaves com senha
- REQ-003: AC-003.1 a AC-003.10 [e2e] — certificados de servidor e usuários, CSR
- REQ-004: AC-004.1 a AC-004.5 [e2e] — CSR recusado, revogação e LCR
- REQ-005: AC-005.1 a AC-005.9 [e2e] — TLS 1.3 e mTLS
- REQ-006: AC-006.1 a AC-006.3 [e2e] — identidade repassada
- REQ-007: AC-007.1, AC-007.2, AC-007.7, AC-007.9 [e2e]; AC-007.3 a AC-007.6, AC-007.8 [unit] — arquivo de chaves
- REQ-008: AC-008.1 a AC-008.3 [unit]; AC-008.4 a AC-008.6 [e2e] — pacote público
- REQ-009: AC-009.4, AC-009.5 [unit]; AC-009.1 a AC-009.3, AC-009.6, AC-009.7 [e2e] — validação e TOFU
- REQ-010: AC-010.1 a AC-010.6, AC-010.8 [unit]; AC-010.7, AC-010.9, AC-010.10 [e2e] — envelope
- REQ-011: AC-011.1, AC-011.2, AC-011.4 a AC-011.8 [unit]; AC-011.3, AC-011.9 a AC-011.11 [e2e] — recebimento
- REQ-013: AC-013.1 a AC-013.4 [e2e] — ataques de transporte
- REQ-014: AC-014.1 a AC-014.7 [e2e] — ataques de mensagem
- REQ-015: AC-015.1 a AC-015.7 [e2e]; AC-015.8 [unit] — testes
- REQ-016: AC-016.1 a AC-016.14 [manual] — vídeo
- REQ-017: AC-017.1 a AC-017.7 [manual] — README e entrega
- REQ-018: AC-018.4 [unit] — restrições (só bibliotecas consolidadas)
- REQ-018: AC-018.6, AC-018.7 [e2e] — restrições (servidor e chaves do cliente)
- REQ-018: AC-018.1, AC-018.2, AC-018.3, AC-018.5 [manual] — restrições (repositório e imagens)

**P1**
- REQ-012: AC-012.1, AC-012.3 [unit]; AC-012.2, AC-012.4 [e2e] — erros úteis, log, higiene de chave

**P2** (reportados à parte, não contam na nota)
- nenhum

Total: 137 ACs (P0: 133 · P1: 4 · P2: 0).

## 9. Rastreabilidade

- **Upstream consumido:** `Projeto Final — Mensageiro Seguro com Docker.pdf` (§1–§17, na raiz) e `docs/visao-geral.md` (C-001), seção 2.2 (etapas), 2.3 (pesos), 2.4 (entregáveis e vídeo), 2.5 (decisões), 5 e 6 (lacunas e dúvidas). Sem constitution no projeto.
- **Downstream emitido:** REQ-001 … REQ-018 e seus ACs (congelados). Consumidos por `tdd`/`spec` adiante e pontuados pelo `eval`.

## 10. Constitution check

Sem constitution no projeto — nada a checar.

## 11. Próximo passo

- [ ] Decisão técnica em aberto → **`rfc`** (Q-01, Q-02, Q-11, Q-12, Q-13 — a critério do Arquiteto)
- [ ] Decisão já tomada, registrar → **`adr`**
- [x] Desenho técnico (o "COMO") não-trivial → **`tdd`** (Arquiteto)
- [ ] Especificar e implementar → **`spec`** (depois do TDD)

**Notas de handoff (o "COMO" tirado dos requisitos):** o Arquiteto decidiu as questões Q-01 a Q-15 e D2, D3, D9 da seção 7 (ADR-001 a ADR-016). Riscos técnicos já levantados em `docs/visao-geral.md` §5 para o desenho: chave do mTLS no `requests`/`ssl` a partir de arquivo; recarga do `ssl_crl` no nginx e LCR vencida; limite de memória do scrypt com n=2^15; serialização canônica do cabeçalho; 400 vs "conexão recusada". D1 (conferência visual das tabelas do PDF) foi resolvida pela pessoa, sem correção.
