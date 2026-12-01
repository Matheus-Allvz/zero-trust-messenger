# Visão geral — Projeto Final "Mensageiro Seguro com Docker"

> Documento de análise (cartão C-001). Só documentação: nada foi implementado.
> Fontes lidas em 30/11/2026:
> - **PDF** = `Projeto Final — Mensageiro Seguro com Docker.pdf` (19 páginas, lido inteiro; citado como "§seção, p. N").
> - **Outras Atividades/** (notebooks e `trabalho.zip`, extraído em `%TEMP%\cripto-analise\trabalho-zip`).
> - **Repositórios** clonados em `%TEMP%\cripto-analise\repos\` (só leitura, nada executado):
>   Identity-Service no commit `5e43fcb` (30/11/2026) e Cofre-AES no commit `9604ed1` (16/09/2026).
>
> Convenções: **[PDF]** = exigido pelo enunciado; **[decisão]** = o enunciado deixa para o aluno; **[não confirmado]** = suposição ou ponto que não deu para verificar só lendo.
> Observação: as tabelas do PDF foram lidas por extração de texto (não deu para gerar imagem das páginas). Onde a extração embaralhou colunas, a ordem foi reconstruída pela leitura sequencial. Os pontos de reconstrução estão marcados com "(reconstruído)". **Pendente: a pessoa confere visualmente as tabelas das p. 2–3, 15–16 e 18.**

---

## 1. Visão geral

### 1.1 O que é o projeto (§1, p. 1–3)
- Projeto **individual**, de porte maior que os laboratórios, da disciplina Criptografia Aplicada (PUC Goiás). É um mensageiro em contêineres Docker. Nele, usuários trocam mensagens **cifradas de ponta a ponta e assinadas**, por um servidor que só se acessa por **HTTPS com mTLS**, sobre uma **ICP (infraestrutura de chaves públicas) própria** (§1, p. 1).
- Cenário: a "Rede Cerrado Saúde" (fictícia) sofreu 3 incidentes: (1) um laudo foi enviado ao paciente errado e não deu para provar quem enviou; (2) uma conta de e-mail foi invadida e meses de dados foram lidos; (3) um resultado chegou alterado e não se sabe onde a alteração aconteceu. O jurídico exige que **nem o provedor de nuvem nem a TI leiam o conteúdo**, com base na LGPD, art. 5º, II e art. 46 (p. 1–2).
- **Modelo de ameaça: o próprio servidor não é confiável.** Por isso, a segurança precisa acompanhar a mensagem do remetente ao destinatário, e não pode depender só do HTTPS (quadro "Em resumo", p. 3).
- Personagens: Alice (médica), Bruno (laboratorista) e Eva (funcionária desligada ou invasora) (p. 2).
- A comprovação é feita por um **vídeo de demonstração** (§15) (p. 1).

### 1.2 Objetivos de aprendizagem (§2, p. 3)
1. Montar uma ICP com AC raiz e AC intermediária, emitindo certificados de servidor e de usuário.
2. Ter um serviço web acessível só por TLS, com mTLS.
3. Usar X25519 + HKDF para cifragem de ponta a ponta.
4. Usar AES-GCM com dados associados (AAD).
5. Assinar com Ed25519, com a chave vinculada a um certificado.
6. Proteger chaves privadas em repouso com scrypt.
7. Detectar e recusar adulteração, repetição, substituição de chave e certificado revogado.
8. Demonstrar com evidências que o servidor não tem acesso ao conteúdo.

### 1.3 Serviços do docker-compose (§3, p. 4; §7, p. 10)

| Serviço | Papel | Tecnologia sugerida |
|---|---|---|
| `ac` | AC raiz (fora do uso rotineiro) e AC intermediária, que emite e revoga certificados | OpenSSL ou Python (`cryptography`) |
| `servidor` | Recebe, armazena e entrega mensagens; publica o diretório de chaves públicas | Python (Flask ou FastAPI) |
| `proxy` | Termina o TLS, exige certificado de cliente, consulta a LCR | nginx |
| `cliente` | Ferramenta de linha de comando de cada usuário (Alice, Bruno, Eva) | Python (`cryptography`, `requests`) |

Regras do compose exigidas na Etapa 1 (§7, p. 10):
- os 4 serviços ficam na rede `mensageiro`;
- só a porta **8443** do `proxy` é publicada no hospedeiro; o `servidor` usa `expose`, e não `ports`;
- o `proxy` recebe o alias de rede **`mensageiro.lab`**, que precisa coincidir com o SAN do certificado do servidor;
- há volumes nomeados para AC, servidor e cada usuário (`dados_alice`, `dados_bruno`, `dados_eva`);
- o `cliente` roda com `command: sleep infinity` e é usado com `docker compose exec`;
- as imagens Python partem de **`python:3.12-slim`**, com versões fixadas em `requirements.txt`;
- chaves e senhas não entram na imagem (`COPY`) nem no repositório: ficam em volumes e num `.env` fora do controle de versão.

### 1.4 Arquitetura (§4, p. 5–8)
- **Duas camadas independentes** (p. 5):
  - **transporte** (TLS 1.3 + mTLS, de cliente até proxy): controla quem entra;
  - **mensagem** (E2EE + assinatura): protege o conteúdo mesmo com o servidor comprometido.
  - "Uma camada não substitui a outra."
- Entre `proxy` e `servidor` o tráfego é **HTTP interno** (diagramas das p. 5 e 6).
- **Regras de arquitetura obrigatórias** (p. 5):
  1. o `servidor` não expõe porta fora da rede interna;
  2. a chave da raiz serve **apenas** para emitir a intermediária;
  3. nenhuma chave privada de usuário sai do contêiner ou volume do cliente;
  4. **toda chave privada gravada em disco é protegida por senha**;
  5. o servidor guarda apenas dados públicos ou cifrados.
- **O que cada componente faz e não faz** (p. 6):

| Componente | Faz | Não faz |
|---|---|---|
| `ac` | emite a partir de CSR, revoga e publica a LCR | não conhece chaves privadas dos usuários e não participa das mensagens |
| `proxy` | valida o certificado do cliente, aplica a LCR e repassa a identidade | não interpreta as mensagens |
| `servidor` | autoriza pela identidade recebida do proxy; guarda o diretório de chaves e as caixas de entrada | não tem chave capaz de decifrar ou assinar |
| `cliente` | gera e guarda chaves, valida chaves alheias, cifra, assina, verifica e decifra | não confia no servidor para nada que envolva conteúdo |

- **Onde fica cada chave** (p. 6–7):

| Chave | Gerada em | Guardada em | Quem conhece a parte pública |
|---|---|---|---|
| Privada da AC raiz | `ac` | volume da AC, com senha, usada uma única vez | todos (raiz distribuída aos clientes e ao proxy) |
| Privada da AC intermediária | `ac` | volume da AC, com senha | todos (vai na cadeia) |
| Privada do certificado do servidor | `proxy` (ou `ac`, entregue por volume) | volume do proxy | clientes, durante o TLS |
| Privada do certificado do usuário (P-256) | `cliente` | arquivo cifrado do usuário | proxy, durante o mTLS |
| Privada Ed25519 do usuário | `cliente` | arquivo cifrado do usuário | todos, pelo diretório do servidor |
| Privada X25519 do usuário | `cliente` | arquivo cifrado do usuário | todos, pelo diretório do servidor |
| Efêmera X25519 | cliente do remetente, a cada mensagem | só na memória; descartada após o envio | destinatário, pelo cabeçalho do envelope |
| Chave AES da mensagem | derivada nos dois clientes por HKDF | só na memória | só remetente e destinatário |

- **Caminho de uma mensagem** (p. 7): Alice abre TLS 1.3 com o proxy, que confere a cadeia e a LCR. O cliente baixa o pacote de Bruno e o valida localmente. Ele monta o envelope e o envia, e o proxy repassa a identidade `alice`. O servidor confere que o remetente do cabeçalho é `alice` e grava o envelope na caixa de Bruno. Bruno baixa e verifica (Etapa 6).
- **Visibilidade de metadados** (p. 7–8):
  - atacante na rede: não vê remetente nem destinatário; vê horário e tamanho aproximados; não vê conteúdo;
  - proxy e servidor: veem remetente, destinatário, horário e tamanho; não veem conteúdo;
  - Bruno: vê tudo;
  - Eva com certificado válido: vê só o que é das próprias mensagens.
  - **Os metadados continuam visíveis ao servidor. Essa limitação precisa constar do README** [PDF].

### 1.5 Estrutura sugerida do repositório (§5, p. 8–9)
`mensageiro/` com `docker-compose.yml`, `README.md`, `ac/` (Dockerfile, `openssl/` com `raiz.cnf` e `intermediaria.cnf`, `scripts/` com criar_raiz, criar_intermediaria, emitir, revogar e gerar_lcr), `proxy/nginx.conf`, `servidor/` (Dockerfile, `app.py`, `requirements.txt`), `cliente/` (Dockerfile, `mensageiro.py` = CLI, `cripto.py` = funções criptográficas, `requirements.txt`) e `volumes/`. A estrutura **pode ser adaptada**, desde que a separação dos serviços e as regras da §4 sejam mantidas (p. 9).

### 1.6 Siglas (§6, p. 9)
AC; LCR (CRL); CSR; X.509; SAN; TLS; mTLS; E2EE; X25519 (DH sobre Curve25519); HKDF (RFC 5869); AES-GCM (cifragem autenticada); AAD (autenticado, não cifrado); Ed25519; scrypt; Nonce (valor de uso único); Repetição/replay (reenvio de mensagem legítima capturada).

---

## 2. Requisitos e etapas

### 2.1 Requisitos de segurança e o problema que cada um resolve (p. 2–3, reconstruído)

| # | Exigência | Problema que resolve no cenário |
|---|---|---|
| R1 | AC própria, com raiz e intermediária | a rede emite a identidade de cada funcionário, ligada ao cadastro funcional, e protege a raiz mantendo-a fora do uso diário |
| R2 | Revogação de certificados (LCR) | um funcionário desligado (Eva) perde o acesso na hora, sem esperar o certificado vencer |
| R3 | HTTPS com TLS 1.3 | ninguém na rede da clínica ou no Wi-Fi lê ou altera o tráfego |
| R4 | mTLS com certificado de cliente | só funcionários com certificado chegam ao servidor; uma senha vazada (incidente 2) não basta |
| R5 | Cifragem de ponta a ponta (X25519, HKDF, AES-GCM) | atende ao jurídico: nuvem e TI só armazenam envelopes ilegíveis |
| R6 | Chave efêmera por mensagem | o vazamento da chave de uma mensagem não expõe as demais |
| R7 | Assinatura Ed25519 | prova quem enviou cada laudo e impede o remetente de negar o envio (incidente 1) |
| R8 | Cabeçalho autenticado (AAD) e verificação do destinatário | impede redirecionar um envelope a outra pessoa |
| R9 | Integridade pelo GCM e pela assinatura | qualquer alteração, no envio ou no armazenamento, é detectada (incidente 3) |
| R10 | Proteção contra repetição | um pedido de exame ou prescrição não pode ser reenviado para gerar ação duplicada |
| R11 | Fixação de chaves e alerta de troca | um servidor comprometido não troca a chave de Bruno pela do invasor sem Alice perceber |
| R12 | Chaves privadas cifradas com scrypt | o furto do notebook ou do disco não entrega as chaves do funcionário |
| R13 | Isolamento dos serviços em contêineres | o servidor de aplicação não fica exposto; a única entrada é o proxy, que exige certificado |

Regra transversal (§17, p. 18): **toda operação criptográfica usa bibliotecas consolidadas (`cryptography`, OpenSSL); é proibido implementar algoritmo "à mão"**.

### 2.2 Etapas, orientações e critérios de verificação

**Etapa 1 — Ambiente Docker (§7, p. 10) — peso 5%**
- Orientações: ver 1.3.
- **Verificação**:
  - `docker compose up -d` sobe tudo e `docker compose ps` mostra os 4 serviços em execução;
  - de dentro do `cliente`, o `servidor` responde pelo nome;
  - do hospedeiro, o `servidor` **não** é alcançável.

**Etapa 2 — ICP (§8, p. 10–11) — peso 15%**
1. Raiz:
   - chave **ECDSA P-384**, autoassinada, validade de **10 anos**;
   - `basicConstraints = critical, CA:TRUE` e `keyUsage = critical, keyCertSign, cRLSign`;
   - CN `AC Raiz Mensageiro <matrícula>`.
2. Intermediária: **ECDSA P-256**, emitida pela raiz, `CA:TRUE, pathlen:0`. Depois disso, os scripts rotineiros não usam mais a chave da raiz.
3. Servidor: emitido pela intermediária **a partir de um CSR**, com SAN `DNS:mensageiro.lab`, `extendedKeyUsage = serverAuth` e **90 dias**.
4. Usuários (Alice, Bruno, Eva):
   - `extendedKeyUsage = clientAuth`;
   - **CN = identificador do usuário** e **e-mail no SAN**;
   - par de chaves gerado **dentro do contêiner cliente**: só o CSR vai para a AC.
5. O script de emissão **recusa um CSR com assinatura inválida** (prova de posse) e **recusa um CSR que peça `CA:TRUE`**.
6. Revogação: base dos certificados emitidos + script que revoga **pelo número de série** e gera uma nova LCR.
- **Verificação**:
  - `openssl verify -CAfile raiz.pem -untrusted intermediaria.pem <cert>` dá OK para o servidor e cada usuário;
  - `openssl x509 -text` mostra as extensões;
  - um CSR adulterado é recusado.

**Etapa 3 — HTTPS com mTLS (§9, p. 11–12) — peso 10%**
1. nginx escuta em 8443, com `ssl_certificate` (servidor + intermediária) e `ssl_certificate_key`.
2. `ssl_protocols TLSv1.3`.
3. `ssl_verify_client on`, `ssl_client_certificate` com a cadeia da AC e `ssl_verify_depth 2`.
4. `ssl_crl` com as LCRs da raiz **e** da intermediária.
5. Repasse de `$ssl_client_verify`, `$ssl_client_s_dn` e `$ssl_client_serial` por cabeçalhos. O servidor **recusa toda requisição cujo cabeçalho de verificação não seja `SUCCESS`**.
6. O cliente confia **só** na raiz do projeto (`verify=raiz.pem`) e apresenta o certificado do usuário.
- **Verificação** (p. 12, reconstruído):

| Teste | Resultado esperado |
|---|---|
| curl sem certificado | recusado (HTTP 400) |
| curl com certificado de outra AC | recusado |
| curl com o certificado de Alice | aceito |
| `openssl s_client -connect mensageiro.lab:8443` | TLS 1.3 e cadeia com três níveis |
| acesso ao servidor pelo hospedeiro, sem passar pelo proxy | impossível |

- Atenção do PDF: o mTLS identifica quem está conectado, mas proxy e servidor **ainda veem o conteúdo das requisições**. O sigilo vem das etapas seguintes.

**Etapa 4 — Chaves dos usuários e proteção em repouso (§10, p. 12–13) — peso 10%**
1. `mensageiro.py registrar <usuario>` gera 3 pares: P-256 (certificado/mTLS), Ed25519 (assinatura) e X25519 (troca de chaves).
2. As privadas vão para **um arquivo único**, cifrado com **AES-256-GCM**:
   - chave derivada por **scrypt com n=2^15, r=8, p=1** e **sal aleatório de 16 bytes**;
   - o **identificador do usuário entra como AAD**.
3. Senha errada produz um erro claro, **sem revelar se o arquivo existe nem qual parte falhou**.
4. Pacote público em JSON com identificador, Ed25519 pública, X25519 pública, certificado PEM e data de publicação:
   - o pacote é **assinado com Ed25519**;
   - a Ed25519 é **vinculada ao certificado** (por exemplo, assinada também com a chave P-256 do certificado).
5. O servidor só aceita a publicação se o **CN do certificado do mTLS coincidir com o identificador do pacote**.
- **Verificação**:
  - o arquivo de chaves não tem trecho legível;
  - senha errada é recusada;
  - o diretório lista Alice e Bruno;
  - Eva publicando como `bruno` é recusada.

**Etapa 5 — Envio E2EE (§11, p. 13–14) — peso 20% (o maior)**
Passos, nesta ordem:
1. Validar o pacote do destinatário: cadeia até a raiz, validade, **LCR**, assinatura do pacote e vínculo Ed25519↔certificado. Qualquer falha interrompe o envio.
2. **TOFU / fixação**: gravar o SHA-256 das chaves públicas de Bruno. Se mudarem depois, alertar e exigir confirmação explícita.
3. Gerar um novo par X25519 efêmero.
4. Calcular o DH entre a efêmera privada e a X25519 pública de Bruno.
5. **HKDF-SHA256**: sal aleatório de 16 B; `info` com protocolo, remetente e destinatário (ex.: `mensageiro-v1|alice|bruno`); saída de 32 B.
6. Cabeçalho: versão, remetente, destinatário, **id de 16 B aleatórios**, carimbo de tempo, efêmera pública e sal.
7. **AES-256-GCM** com nonce aleatório de 12 B e o **cabeçalho serializado como AAD**.
8. **Ed25519 sobre `cabecalho || nonce || cifrado`**.
9. Envio em JSON, com os binários em Base64. Envelope: `{cabecalho:{versao,de,para,id,momento,efemera_pub,sal}, nonce, cifrado (texto cifrado+etiqueta GCM), assinatura}`.
- **Justificativas obrigatórias no README** [PDF]:
  - por que a X25519 é efêmera;
  - por que o cabeçalho vai como AAD e não é cifrado;
  - por que se assina o cifrado e não o texto claro;
  - por que remetente e destinatário entram no `info` da HKDF.
- **Verificação**:
  - o envelope armazenado não contém o texto;
  - o mesmo texto enviado duas vezes gera envelopes completamente diferentes;
  - o servidor só aceita se o remetente do cabeçalho coincidir com o certificado do mTLS.

**Etapa 6 — Recebimento e proteção contra repetição (§12, p. 14–15) — peso 15%**
Verificações, nesta ordem (a mensagem só aparece se passar em todas; se falhar, é descartada e o motivo registrado):

| Nº | Verificação | Ataque que impede |
|---|---|---|
| 1 | o destinatário do cabeçalho é o próprio usuário | envelope redirecionado |
| 2 | pacote do remetente válido: cadeia, validade, LCR e **chave fixada** | substituição de chave, certificado revogado |
| 3 | assinatura Ed25519 confere | falsificação de remetente, adulteração |
| 4 | carimbo de tempo dentro da janela (ex.: +5 min / −7 dias) | mensagens antigas reapresentadas |
| 5 | id da mensagem ainda não recebido (registro local) | replay |
| 6 | decifragem AES-GCM com o cabeçalho como AAD não falha | adulteração do cifrado ou do cabeçalho |

- Orientações adicionais:
  - apagar da memória a chave derivada;
  - opcionalmente, confirmar o recebimento ao servidor, que então remove o envelope;
  - mensagens decifradas só podem ser guardadas no arquivo cifrado ou em outro protegido do mesmo modo;
  - os erros mostrados ao usuário são úteis ("assinatura inválida", "mensagem repetida") e os detalhes vão para um log.
- **Verificar a assinatura antes de decifrar** evita gastar processamento e evita **oráculo** de erro de decifragem (p. 15).
- **Verificação**:
  - Bruno lê a mensagem de Alice;
  - o reenvio é recusado como repetido;
  - 1 byte alterado leva à recusa;
  - Eva não decifra o que é de Bruno.

**Etapa 7 — A atacante Eva (§13, p. 15–16) — peso 10%**
`mensageiro.py atacar <cenario>` (tabela reconstruída):

| Cenário | O que Eva faz | Resultado esperado | Mecanismo que bloqueia |
|---|---|---|---|
| `sem-certificado` | conecta-se sem certificado de cliente | conexão recusada pelo proxy | R4 / Etapa 3 |
| `ac-falsa` | cria a própria AC e um certificado `alice` | conexão recusada pelo proxy | `ssl_client_certificate` (só a AC do projeto) |
| `publicar-como-bruno` | publica um pacote com id `bruno` | recusado pelo servidor | Etapa 4.5 (CN = id) |
| `ler-servidor` | lê os envelopes armazenados (servidor comprometido) | nenhum texto legível | R5 |
| `adulterar` | altera 1 byte do cifrado ou do cabeçalho | Bruno recusa | assinatura + GCM/AAD |
| `redirecionar` | troca o destinatário de um envelope | Bruno ou o destinatário recusam | verificação 1 + AAD + assinatura + `info` da HKDF |
| `repetir` | reenvia a Bruno um envelope já entregue | recusado como repetido | verificação 5 |
| `falsificar` | remetente `alice`, assinado com a chave de Eva | recusada: assinatura inválida | verificação 3 |
| `trocar-chave` | troca no servidor o pacote de Bruno pelo de Eva | alerta de chave alterada no cliente de Alice | fixação (Etapa 5.2) |
| `revogado` | tenta conectar depois de ter o certificado revogado | conexão recusada pela LCR | `ssl_crl` |

- Para cenários que exigem privilégio de servidor, **o comando pode acessar o volume do servidor diretamente**, simulando a invasão (p. 16).
- Cada cenário termina com uma linha clara, ex.: `[ataque redirecionar] BLOQUEADO — destinatário não confere`.

**Etapa 8 — Testes automatizados (§14, p. 16–17) — peso 5%**
- O `testar.sh` (ou `testes.py`), com os contêineres no ar:
  - recria a AC do zero;
  - registra Alice, Bruno e Eva;
  - troca mensagens nos dois sentidos;
  - executa **todos** os cenários da Etapa 7.
- Cada teste imprime `OK` ou `FALHOU` e, ao final, o total de aprovados. Recomenda-se `pytest` para `cripto.py`.
- **Verificação**: a partir de um clone limpo, `docker compose up -d --build` + `./testar.sh` rodam sem intervenção manual e com todos os testes aprovados.

**Vídeo (§15, p. 17) — peso 10%** — ver 2.4.

### 2.3 Critérios de avaliação (§17, p. 18, reconstruído pela ordem)
Os pesos são: Etapa 1 = 5%, E2 = 15%, E3 = 10%, E4 = 10%, **E5 = 20%**, E6 = 15%, E7 = 10%, E8 = 5% e Vídeo = 10% (soma 100%).
**Um item que não aparece no vídeo não conta como entregue.** A avaliação considera o vídeo e o código.

### 2.4 Entregáveis (§16, p. 18) e roteiro do vídeo (§15, p. 17)
Entregáveis:
1. Repositório (link Git ou .zip) **sem chaves privadas, senhas nem volumes de dados**.
2. `README.md` com:
   - instruções para subir e testar;
   - as **4 justificativas da Etapa 5**;
   - a **limitação de metadados** (p. 8).
3. Vídeo: YouTube não listado, Google Drive ou OneDrive, com permissão de visualização.

Vídeo: captura de tela com narração, **10 a 15 min**, sem precisar aparecer na câmera, terminal em fonte legível. Pode ser editado para tirar esperas, mas os comandos precisam ser **executados de fato**, sem montar trechos de execuções diferentes. Ferramentas sugeridas: OBS, captura nativa ou gravação do Teams.

| # | Bloco do roteiro | O que mostrar | Etapa |
|---|---|---|---|
| 1 | Apresentação (≤ 1 min) | nome, matrícula, arquitetura mostrando o `docker-compose.yml` | E1 |
| 2 | Subida | `docker compose up -d --build` a partir de estado limpo e `docker compose ps` | E1 |
| 3 | AC | criação da raiz e da intermediária; `openssl x509 -text` de um certificado de usuário | E2 |
| 4 | HTTPS/mTLS | sem certificado (recusado), com certificado (aceito); versão do TLS | E3 |
| 5 | Registro | registro de Alice e Bruno; exibição do arquivo de chaves cifrado | E4 |
| 6 | Mensagens | Alice→Bruno; envelope no servidor sem o texto; Bruno lê; Bruno responde | E5/E6 |
| 7 | Ataques | todos os cenários da E7, comentando o mecanismo de cada bloqueio | E7 |
| 8 | Revogação | revogar Eva e nova tentativa de conexão | E2/E3/E7 |
| 9 | Testes | execução completa do `testar.sh` | E8 |
| 10 | Código | funções de envio e de recebimento em `cripto.py`, comentadas | E5/E6 |

### 2.5 Decisões que o enunciado deixa para o aluno
| Decisão | Onde o PDF abre a opção |
|---|---|
| AC em OpenSSL (scripts) ou Python `cryptography` | §3, p. 4 |
| Flask ou FastAPI no servidor; banco do servidor (o PDF diz só "banco") | §3, p. 4; diagrama p. 5 |
| Onde gerar a chave do servidor (`proxy` ou `ac` + volume) | p. 7 |
| Adaptar a estrutura de pastas | §5, p. 9 |
| `testar.sh` ou `testes.py`; pytest recomendado | §14, p. 16–17 |
| Forma de vincular Ed25519 ao certificado ("por exemplo" assinar com a chave P-256) | §10.4, p. 12 |
| Formato exato do pacote e do envelope (serialização canônica do cabeçalho usado como AAD e na assinatura) | §10.4 e §11, p. 12–14 (só os campos são fixados) |
| Janela de tempo ("por exemplo" +5 min / −7 dias) | §12, p. 15 |
| Confirmar o recebimento e apagar no servidor (opcional) | §12, p. 15 |
| Guardar mensagens decifradas localmente (opcional, só se cifradas) | §12, p. 15 |
| Domínio dos e-mails no SAN; identificadores dos usuários (CN) | §8.4, p. 11 |
| Como o CSR sai do cliente e chega à AC, e como o certificado volta (volume compartilhado, `docker compose cp`, endpoint…) | §8.4, p. 11 (só diz "somente o CSR vai para a AC") |
| Como o cliente obtém a LCR para validar pacotes (Etapa 5.1) e como o proxy recarrega a LCR depois de revogar | §9.4, §11.1 |
| Extensões opcionais, sem acréscimo de peso: grupos, OCSP, ratchet estilo Signal, interface web, anexos | §18, p. 19 |

### 2.6 Referências do PDF (§19, p. 19)
RFC 8446 (TLS 1.3), RFC 5280 (X.509/CRL), RFC 7748 (X25519), RFC 5869 (HKDF), RFC 8032 (EdDSA), RFC 7914 (scrypt), NIST SP 800-38D (GCM), Signal X3DH, documentação do `cryptography` e do `ngx_http_ssl_module`.

### 2.7 Lista de conferência: seção do PDF → onde foi documentada
| Seção do PDF | Páginas | Onde está aqui |
|---|---|---|
| Capa / §1 Apresentação, Contexto, Justificativa das exigências | 1–3 | 1.1, 2.1 |
| §2 Objetivos | 3 | 1.2 |
| §3 Visão geral do cenário | 4 | 1.3, 1.4 (fluxo) |
| §4 Arquitetura (regras, camadas, responsabilidades, chaves, caminho, visibilidade) | 5–8 | 1.4 |
| §5 Estrutura sugerida | 8–9 | 1.5 |
| §6 Siglas | 9 | 1.6 |
| §7 Etapa 1 | 10 | 1.3, 2.2 |
| §8 Etapa 2 | 10–11 | 2.2 |
| §9 Etapa 3 | 11–12 | 2.2 |
| §10 Etapa 4 | 12–13 | 2.2 |
| §11 Etapa 5 | 13–14 | 2.2 |
| §12 Etapa 6 | 14–15 | 2.2 |
| §13 Etapa 7 | 15–16 | 2.2 |
| §14 Etapa 8 | 16–17 | 2.2 |
| §15 Vídeo | 17 | 2.4 |
| §16 Entrega | 18 | 2.4 |
| §17 Critérios de avaliação | 18 | 2.3 (+ regra de bibliotecas em 2.1) |
| §18 Extensões opcionais | 19 | 2.5 |
| §19 Referências | 19 | 2.6 |

---

## 3. Material de apoio (`Outras Atividades/`)

| Item | O que é | Etapa/requisito que atende | Grau | O que reaproveitar |
|---|---|---|---|---|
| `Hash_HMAC_Senhas (1) (1).ipynb` | Estudo dirigido do Módulo 5 (hash, HMAC, Merkle, compromisso, senhas), com laboratório L1–L9 já resolvido | R12/Etapa 4 (conceito de KDF de senha, sal de 16 B com `secrets`, `compare_digest`); Etapa 5.2 (SHA-256 como impressão digital para fixação); Etapa 6.4 (janela de tempo, por analogia ao webhook do L6) | **Parcial (conceitual)** | Padrões: sal com `secrets.token_bytes(16)` (célula 9); `hashlib.scrypt(..., n, r, p, maxmem=...)` (célula 61); janela de tolerância de carimbo (L6, célula 81); comparação em tempo constante. **Não reaproveitar**: L5 (HMAC "à mão") por causa da proibição da §17; PBKDF2 do L8 (o projeto exige **scrypt**). Divergência: o notebook cita OWASP scrypt N=2^17 (célula 56), mas o projeto **fixa N=2^15** (§10.2); vale o PDF. |
| `Laboratorio_2FA_Email_SMS_(1) (1).ipynb` | Laboratório de 2FA (PBKDF2, OTP em HMAC, e-mail por SMTP/TLS, SMS via Twilio, Gradio), com tarefas resolvidas | Etapa 4.3 (mensagem de erro genérica que não revela existência: Passo 6, célula 31); Etapa 6/8 (estilo de teste `OK`/`FALHA` com relatório: células 46 e 48; uso único e expiração ≈ replay e janela de tempo: Passo 7) | **Parcial (padrões de teste e de mensagens de erro)** | A função `testar(descricao, condicao)` como base do `testar.sh`/`testes.py` (Etapa 8); a ideia "uso único + expiração + tentativas" como analogia para a Etapa 6. Nenhum código de cripto vai direto: o projeto não usa OTP, e-mail, SMS nem Gradio. Credenciais vêm do Colab Secrets (célula 4), sem segredo escrito no notebook. |
| `trabalho.zip` | Laboratório "Assinaturas Digitais e Certificados (Docker)" (T1–T9), já feito, com correção automática 100% (`saida/resultado_correcao.txt`) | Etapas 2 e 3 quase inteiras, mais o cenário `revogado` da E7 | **Parcial alto** | Detalhes abaixo. |
| *(arquivo pessoal)* | Arquivo pessoal sem relação com a disciplina | — | **Ignorado** (não aberto, conforme o cartão) | — |

### 3.1 Arquivos de dentro do `trabalho.zip`
| Arquivo | Conteúdo (com linha) | Atende | Grau | Ajustes necessários para o projeto |
|---|---|---|---|---|
| `openssl/raiz.cnf` | `[ca]` com `database/serial/crlnumber`, `default_md sha384`, `copy_extensions = none` (l. 20); `[v3_ac_raiz]` com `CA:TRUE` + `keyCertSign, cRLSign` críticos (l. 35–39); `[v3_ac_inter]` com `pathlen:0` (l. 42–46) | E2.1, E2.2, E2.6 | **Total** para as extensões | Mudar o CN para `AC Raiz Mensageiro <matrícula>`. `copy_extensions = none` ajuda a ignorar pedidos de `CA:TRUE`, mas **não recusa** o CSR, e o PDF exige recusar (E2.5). |
| `openssl/intermediaria.cnf` | `[v3_servidor]` com SAN `DNS:web.lab.local`, `serverAuth` (l. 35–41); `[v3_cliente]` com `clientAuth, emailProtection` (l. 44–49) | E2.3, E2.4 | **Parcial** | SAN → `DNS:mensageiro.lab`; `v3_cliente` precisa de **SAN com e-mail** (hoje não tem). Avaliar se mantém `emailProtection`/`nonRepudiation`: o PDF pede só `clientAuth`. |
| `scripts/_comum.sh` | `preparar_ac` (index, serial aleatório, crlnumber) (l. 14–19) | E2.6 | Total | Reaproveitar como está (em `ac/scripts`). |
| `scripts/t3_ac_raiz.sh` | raiz P-384, 3650 dias, `-sha384` (l. 9–16) | E2.1 | **Total**, exceto a senha | `genpkey` **sem cifragem** (l. 9): falta proteger com senha (`-aes256` + `-pass`), exigido na §4 e na tabela da p. 6. |
| `scripts/t4_ac_intermediaria.sh` | intermediária P-256 via CSR + `openssl ca` (l. 9–21) | E2.2 | Total, exceto a senha | Idem, chave sem senha (l. 9). |
| `scripts/t5_servidor.sh` | chave P-256, CSR, emissão por 90 dias, `fullchain.pem` (l. 10–24) | E2.3, E3.1 | **Total** (adaptando o nome) | Trocar `web.lab.local` por `mensageiro.lab`; decidir onde a chave é gerada (proxy ou ac). |
| `scripts/t7_cliente.sh` | chave + CSR + emissão `v3_cliente`; `acs-confiaveis.pem` = raiz + intermediária (l. 11–21) | E2.4, E3.3 | **Parcial** | No projeto, a chave e o CSR são gerados **no contêiner cliente** (pela CLI `registrar`). Só a parte `openssl ca` (emissão) vai para a AC. |
| `scripts/t8_revogacao.sh` | revogação com motivo, `-gencrl` da intermediária e da raiz, `crl.pem` = raiz + intermediária (l. 19–26) | E2.6, E3.4, E7 `revogado` | **Total** (adaptando) | O PDF pede revogar **pelo número de série** (o script revoga pelo arquivo `.crt`: l. 19). Adaptar para localizar `emitidos/<serial>.pem`. |
| `scripts/t1_assinar.sh`, `t2_verificar_lote.sh`, `t9_cms.sh` | RSA-PSS/ECDSA, verificação de lote, CMS `.p7s` | — | **Nenhum** | Fora do escopo (o projeto assina com Ed25519 via `cryptography`). |
| `scripts/t6_site.sh`, `limpar.sh` | página HTML; limpeza da pasta `saida` | E8 (recriar a AC do zero, só a ideia) | Nenhum / ideia | — |
| `web/lab.conf` | nginx: `ssl_certificate` fullchain, `ssl_protocols TLSv1.2 TLSv1.3` (l. 12), `ssl_verify_client optional` (l. 19), `ssl_verify_depth 2`, `ssl_crl` (l. 31), checagem de `$ssl_client_verify` (l. 24) | E3 | **Parcial alto** | Exigir **`TLSv1.3` apenas**; **`ssl_verify_client on`** (com `optional` a resposta é 403 da location, e o PDF espera HTTP 400); `listen 8443`; trocar `return` por `proxy_pass` para o `servidor` com `proxy_set_header` de `$ssl_client_verify`, `$ssl_client_s_dn` e `$ssl_client_serial`. |
| `aluno.env` | nome e **matrícula** do aluno (não transcritos aqui) | E2.1 (CN da raiz) e vídeo (bloco 1) | Dado | Usar a matrícula num `.env` fora do Git. |
| `saida/**` (certificados, LCRs, `index.txt`, **arquivos `.key`**) | artefatos gerados do lab: inclui chaves privadas da raiz, da intermediária, do servidor e dos clientes | — | **Nenhum** | **Não reaproveitar**: o projeto deve recriar a AC do zero (E8) e o repositório não pode conter chaves (§16). **Confirmado** (só a 1ª linha de cada `.key` foi lida, com aprovação da pessoa): as 7 chaves (`raiz`, `inter`, `servidor`, `aluno`, `revogado`, `t1/ec`, `t1/rsa`) começam com `BEGIN PRIVATE KEY`, ou seja, PKCS#8 **sem cifragem** (uma chave cifrada viria como `BEGIN ENCRYPTED PRIVATE KEY`). Isso bate com os scripts (`genpkey` sem `-aes256`). |
| `saida/resultado_correcao.txt` | correção automática: T1–T9 OK, 100% | — | Evidência | Confirma que o fluxo OpenSSL e o mTLS do lab funcionaram, inclusive "revogado negado (400)" (l. 21). |

---

## 4. Análise dos repositórios

### 4.1 Cofre-AES — `github.com/Matheus-Allvz/Cofre-AES` (commit `9604ed1`, 16/09/2026)
- **Stack**:
  - Python + FastAPI + Uvicorn, persistência no **Supabase** (Postgres via `supabase`/`postgrest`);
  - cripto com **PyCryptodome** (`requirements.txt` l. 23), embora `cryptography==50.0.1` também esteja listado (l. 7);
  - Docker com `python:3.14-slim` (`Dockerfile` l. 1); deploy por workflow para VPS.
- **O que implementa**: API de cofre de senhas. Por cofre:
  - chave derivada da senha-mestra por **PBKDF2-HMAC-SHA256** com 210 000 iterações e sal de 16 B (`app/cripto.py` l. 9–34);
  - segredos cifrados com **AES-256-GCM**, nonce aleatório de 12 B e **AAD** `cofre_id|segredo_id` (`app/cripto.py` l. 37–78; `app/main.py` l. 72);
  - "verificador" cifrado para checar a senha-mestra (l. 62–74).
  - O README justifica os parâmetros (l. 173–203) e tem testes documentados: nonces distintos, senha errada, visão do invasor, adulteração e troca entre registros (`testes/resultados.md`).
- **Requisitos do projeto que cobre**:
  - **parcialmente R12/Etapa 4.2**: o padrão "KDF de senha → AES-256-GCM com AAD de identificador → nonce de 12 B" é exatamente o formato pedido para o arquivo de chaves;
  - conceitualmente, o R9 (detecção de adulteração pelo GCM) e o cenário "troca entre registros", análogo ao `redirecionar`.
- **Lacunas e conflitos**:
  - KDF: **PBKDF2**, quando o projeto exige **scrypt n=2^15, r=8, p=1** (§10.2).
  - Biblioteca: PyCryptodome. A §17 cita "bibliotecas consolidadas (`cryptography`, OpenSSL)", e o restante do projeto (X25519/Ed25519/HKDF/X.509) depende de `cryptography`. Misturar as duas não traz ganho. Se PyCryptodome é aceito, está **em dúvida** (D6).
  - Modelo de confiança **oposto** ao do projeto: a senha-mestra vai para o **servidor** no cabeçalho `X-Senha-Mestra` e é o servidor que cifra e decifra (`app/main.py` l. 63–98). No mensageiro, o servidor não pode ter chave nenhuma (§4).
  - Erros que distinguem "cofre não encontrado" (404) de "senha incorreta" (401) (`app/main.py` l. 23 e 33) vão contra a Etapa 4.3 (não revelar se o arquivo existe nem qual parte falhou).
  - Não tem X25519, Ed25519, HKDF, certificados, TLS nem mTLS.
  - Docker em `python:3.14-slim`, mas o projeto exige `python:3.12-slim` (§7.5). Se `cryptography==50.0.1` funciona em 3.12: **[não confirmado]**.
  - `.env.exemplo` não foi lido (a Aracne bloqueou a leitura de arquivos `.env`); não é necessário para a recomendação.
- **Recomendação: extrair trechos (padrão), não reaproveitar o código como está.** Reescrever, com `cryptography`, uma função `cifrar_arquivo_chaves`/`abrir_arquivo_chaves` no `cliente/cripto.py`, seguindo o mesmo desenho de `cifrar`/`decifrar` + AAD (`app/cripto.py` l. 37–59), com **`Scrypt`** no lugar de PBKDF2 e **`AESGCM`** no lugar de `Crypto.Cipher.AES`. Aproveitar também o texto do README sobre GCM, nonce e AAD (l. 186–203) como base para as justificativas da Etapa 5. A API, o Supabase e o deploy devem ser descartados. Motivo: o algoritmo de KDF, a biblioteca e o lugar onde a cifragem acontece divergem do enunciado; só o padrão de cifragem autenticada com AAD é compatível.

### 4.2 Identity-Service — `github.com/Matheus-Allvz/Identity-Service` (commit `5e43fcb`, 30/11/2026; 87 commits)
- **Stack**:
  - **C# / .NET 10** (`global.json`: SDK 10.0.402), ASP.NET Core, EF Core + **PostgreSQL com RLS**, **Redis**, **Kafka**, OpenTelemetry (`src/IdentityService/IdentityService.csproj` l. 3–15);
  - Docker com blue/green; workflows de deploy para AWS e VPS;
  - grande volume de especificação metodológica (Etapa1/, Etapa2/).
- **O que implementa**:
  - microsserviço multi-tenant de identidade: login, refresh com família de tokens e revogação da família (`M02Refresh/SessionStore.cs` l. 28–92), troca de contexto, tenants, membros, impersonation, RBAC, contas de serviço (client credentials), JWKS;
  - **JWT assinado com RSA/RS256** (`M00Transversal/Auth/SigningKeyProvider.cs` l. 18–44; `M07Chaves/TokenIssuer.cs` l. 165);
  - senhas com **Argon2id** m=19456, t=2, p=1 e comparação em tempo constante, com verificação "dummy" contra enumeração (`M01Login/PasswordHasher.cs` l. 56–131).
- **Requisitos do projeto que cobre**: **nenhum de forma direta.** Há só paralelos conceituais:
  - revogação imediata de sessões (≈ R2, mas por JWT/refresh, não por X.509/LCR);
  - mensagem de erro sem enumeração (≈ Etapa 4.3);
  - refresh de uso único com detecção de reuso (≈ ideia de replay, R10).
- **Lacunas e conflitos**:
  - Linguagem e stack incompatíveis: o PDF sugere Python (`cryptography`, Flask/FastAPI, `requests`) e `python:3.12-slim`.
  - Identidade por **senha + JWT**, quando o projeto exige identidade por **certificado X.509 + mTLS**. A própria justificativa R4 diz que "senha vazada não basta".
  - Algoritmos sem nada em comum com o projeto: RSA/RS256 e Argon2id. O projeto pede ECDSA P-384/P-256, Ed25519, X25519, HKDF, AES-GCM e scrypt.
  - Não tem ICP, LCR, TLS/mTLS nem E2EE. O servidor é a autoridade de confiança, o que contraria o modelo de ameaça do projeto (servidor não confiável, p. 3).
  - Dependências pesadas (Postgres, Redis, Kafka) fora do escopo dos 4 serviços.
- **Recomendação: descartar como base de código.** Vale apenas como referência conceitual, sem copiar código. Ideias que podem ser citadas no README ou no vídeo:
  - verificação "dummy" para não revelar se o usuário existe (`PasswordHasher.cs` l. 80–131), útil como inspiração para a Etapa 4.3;
  - a disciplina de especificação e evidências.
  Motivo: linguagem, modelo de identidade e todos os algoritmos divergem, e nenhum trecho é aproveitável num cliente/servidor Python com `cryptography`.

### 4.3 Resumo das recomendações
| Fonte | Recomendação | Uso principal |
|---|---|---|
| `trabalho.zip` (cnf + scripts t3/t4/t5/t7/t8 + lab.conf) | **Adaptar** | Base direta das Etapas 2 e 3 (≈ 25% da nota) |
| Cofre-AES | **Extrair padrão** (reescrever com `cryptography` + scrypt) | Arquivo de chaves cifrado (Etapa 4.2) e texto de justificativas |
| Notebook Hash/HMAC | Referência conceitual | scrypt, sal, `compare_digest`, janela de tempo |
| Notebook 2FA | Referência de padrão de teste e de mensagens | `testar.sh`/`testes.py` (E8), erro genérico (E4.3) |
| Identity-Service | **Descartar** (só ideias) | — |

---

## 5. Lacunas e próximos passos

O que **nenhum** material existente cobre (precisa ser feito do zero):
1. `docker-compose.yml` com os 4 serviços, a rede `mensageiro`, o alias `mensageiro.lab`, só a porta 8443 publicada e os volumes nomeados (E1).
2. **Proteção por senha das chaves da AC** (`-aes256`/`-pass`) e, se for exigido, da chave do servidor no nginx (`ssl_password_file`). Ver D3.
3. **Script de emissão que recusa** CSR com assinatura inválida (`openssl req -verify`) e CSR que peça `CA:TRUE` (inspecionar as extensões do CSR). Revogação **por número de série** (E2.5–2.6).
4. Fluxo CSR cliente → AC → certificado → cliente (decisão em 2.5).
5. `servidor` (Flask/FastAPI):
   - checa o cabeçalho `SUCCESS`;
   - autoriza pelo CN;
   - mantém o diretório de pacotes e as caixas de entrada;
   - recusa publicação ou envio cujo id/remetente ≠ CN (E3.5, E4.5, E5).
6. `cliente/cripto.py`:
   - geração dos 3 pares;
   - arquivo único scrypt + AES-256-GCM com AAD = id;
   - pacote assinado e vínculo Ed25519↔certificado;
   - validação de cadeia, validade e LCR em Python;
   - fixação SHA-256 (TOFU) com alerta;
   - envelope (X25519 efêmera, HKDF com `info`, AES-GCM com AAD, Ed25519);
   - recebimento com as 6 verificações em ordem;
   - registro de ids e log técnico (E4–E6).
7. `mensageiro.py atacar <cenario>` com os 10 cenários, incluindo o acesso ao volume do servidor (E7).
8. `testar.sh`/`testes.py` idempotente, recriando a AC do zero, + pytest de `cripto.py` (E8).
9. README com as 4 justificativas da E5 e a limitação de metadados.
10. Roteiro operacional do vídeo cobrindo os 10 blocos (lembrar: o que não aparece no vídeo não conta).

Riscos técnicos a tratar no desenho (marcados como **[não confirmado]**; precisam de teste na implementação):
- **Chave do mTLS cifrada vs. `requests`**: o `ssl.SSLContext.load_cert_chain` do Python carrega certificado e chave **a partir de caminhos de arquivo** (aceita senha só para PEM cifrado no formato do OpenSSL, não para o arquivo próprio scrypt+GCM). Será preciso decidir como apresentar a chave P-256 ao TLS sem violar "toda chave em disco protegida por senha". Opções: exportar temporariamente um PEM PKCS#8 cifrado com a mesma senha, ou usar um arquivo em memória (tmpfs). Fonte: documentação do módulo `ssl` do Python (`load_cert_chain(certfile, keyfile=None, password=None)`).
- **nginx e LCR**: o nginx lê o `ssl_crl` ao iniciar ou recarregar. Depois de revogar, será preciso `nginx -s reload` (ou reiniciar o proxy) para o cenário `revogado` funcionar. Além disso, uma LCR **vencida** (`default_crl_days`) pode fazer o OpenSSL recusar todos os clientes. Nos dois casos: **[não confirmado]**, conferir na implementação.
- **`hashlib.scrypt` com n=2^15, r=8** usa cerca de 32 MiB e pode estourar o limite padrão de memória do OpenSSL sem `maxmem` **[não confirmado]**. O `Scrypt` da biblioteca `cryptography` é o caminho coerente com a §17.
- **Serialização do cabeçalho**: AAD e assinatura precisam usar **os mesmos bytes** dos dois lados. Definir uma serialização canônica (por exemplo, JSON com chaves ordenadas e sem espaços).
- **HTTP 400 vs "conexão recusada"**: com `ssl_verify_client on`, o nginx completa o TLS e responde **400** quando não há certificado ou ele é inválido/revogado (comportamento documentado no `ngx_http_ssl_module`, seção de tratamento de erros; o próprio lab registrou "revogado negado (400)"). A saída do `atacar` deve tratar 400 como "recusado pelo proxy". Ver D2.

Próximos passos sugeridos (ordem das etapas do PDF, já que o PDF recomenda verificar cada etapa antes da seguinte, p. 1):
1. E1 compose vazio;
2. E2 adaptando os scripts do zip;
3. E3 adaptando o `lab.conf`;
4. E4 `registrar` + arquivo cifrado (padrão Cofre-AES com scrypt);
5. E5/E6;
6. E7;
7. E8;
8. README;
9. ensaio e gravação do vídeo.

---

## 6. Dúvidas em aberto

| # | Dúvida | Por que importa | Quem decide |
|---|---|---|---|
| D1 | As tabelas das p. 2–3, 15–16 e 18 (exigência→problema, cenários da Eva, pesos) foram reconstruídas por extração de texto. A correspondência linha a linha precisa de conferência visual. | Os pesos e os resultados esperados orientam a prioridade | **Pendente — a pessoa confere no PDF** |
| D2 | Etapa 3 diz "recusado (HTTP 400)"; Etapa 7 diz "conexão recusada pelo proxy" para `sem-certificado`, `ac-falsa` e `revogado`. Um 400 após o handshake conta como "conexão recusada"? | Define o que o `atacar` deve imprimir e o que mostrar no vídeo | Professor ou dono |
| D3 | "Toda chave privada gravada em disco é protegida por senha" (p. 5) vale também para a chave do certificado do servidor no volume do proxy? A tabela da p. 7 diz só "volume do proxy", sem citar senha. | Exige `ssl_password_file` no nginx (que é, ele próprio, um segredo em disco) | Dono (ou professor) |
| D4 | Formato dos identificadores dos usuários (`alice`, `bruno`, `eva`?) e domínio dos e-mails no SAN | CN = id (E2.4) e checagens de autorização no servidor | Dono |
| D5 | Matrícula no CN da raiz: usar a mesma do `aluno.env` do zip? (não transcrita aqui) | E2.1 e bloco 1 do vídeo | Dono |
| D6 | Outras bibliotecas "consolidadas" além de `cryptography`/OpenSSL (ex.: PyCryptodome) são aceitas? | Só afeta se quiser reaproveitar o código do Cofre-AES literalmente; a recomendação acima evita a dúvida | Professor |
| D7 | Prazo de entrega e forma de envio (Moodle, e-mail?) não aparecem no PDF | Planejamento | Dono |
| D9 | O registro local de ids recebidos (Etapa 6.5) e o arquivo de chaves fixadas (Etapa 5.2) precisam ser cifrados? O PDF exige cifragem só para chaves privadas e mensagens decifradas. | Coerência com "o furto do notebook não entrega…" | Dono (decisão técnica) |
