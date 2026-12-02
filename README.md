# Mensageiro Seguro com Docker

Mensageiro em contêineres no qual usuários trocam mensagens **cifradas de ponta a ponta e assinadas**, por um
servidor que só se acessa por **HTTPS com mTLS**, sobre uma **ICP própria** (AC raiz + AC intermediária).
Projeto individual da disciplina Criptografia Aplicada. Os usuários de exemplo são Alice, Bruno e Eva (atacante);
o cenário e os domínios são fictícios.

O servidor **não é confiável** neste modelo: ele só guarda dados públicos e envelopes cifrados. Duas camadas
independentes protegem o tráfego:

- **transporte** (TLS 1.3 + mTLS, do cliente até o proxy): controla quem entra;
- **mensagem** (X25519 + HKDF + AES-GCM + Ed25519): protege o conteúdo mesmo com o servidor comprometido.

## Serviços

| Serviço | Papel |
|---|---|
| `ac` | AC raiz e AC intermediária (OpenSSL): emite certificados a partir de CSR, revoga e gera a LCR |
| `proxy` | nginx: termina o TLS 1.3, exige certificado de cliente, aplica a LCR e repassa a identidade ao servidor |
| `servidor` | Flask/gunicorn: diretório de pacotes públicos e caixas de entrada (só vê dados públicos ou cifrados) |
| `cliente` | CLI `mensageiro.py` de cada usuário (Alice, Bruno, Eva); tudo o que é privado nasce e fica aqui |

Os quatro ficam na rede `mensageiro`. Só a porta **8443** do `proxy` é publicada no hospedeiro (configurável por
`PORTA_PROXY`); o `servidor` usa apenas `expose`. O `proxy` tem o alias de rede `mensageiro.lab`, que é o SAN do
certificado do servidor.

## Requisitos

- Docker com Docker Compose v2 (testado com Docker 29.7.2).
- Um shell Bash no hospedeiro (Linux, macOS ou Git Bash no Windows) e `openssl` (usado por `scripts/gerar_env.sh`).
- A porta 8443 livre (ou outra, definida em `PORTA_PROXY` no `.env`).

Todos os comandos abaixo rodam na raiz do repositório.

## Como subir

```bash
# 1. gera o .env com segredos aleatórios (fica fora do Git; não sobrescreve um .env existente)
scripts/gerar_env.sh

# 2. constrói as imagens e sobe os 4 serviços
docker compose up -d --build
docker compose ps

# 3. cria a ICP: raiz, intermediária, LCR e o certificado do servidor (entregue ao proxy)
scripts/inicializar_pki.sh
```

O `.env` leva uma variável `MATRICULA`, usada no nome da AC raiz. Sem ela, `gerar_env.sh` usa um valor provisório e
avisa; para usar a sua, rode `MATRICULA=<sua> scripts/gerar_env.sh`. O valor fica só no `.env` local.

Para recomeçar do zero: `scripts/inicializar_pki.sh --recriar` apaga o **conteúdo** dos volumes (AC, proxy,
servidor e usuários) e recria a ICP; `docker compose down -v` remove também os volumes.

### Registrar usuários

```bash
MENSAGEIRO_SENHA='<senha de alice>' scripts/registrar_usuario.sh alice
MENSAGEIRO_SENHA='<senha de bruno>' scripts/registrar_usuario.sh bruno
MENSAGEIRO_SENHA='<senha de eva>'   scripts/registrar_usuario.sh eva
```

Sem `MENSAGEIRO_SENHA`, o script pergunta a senha. Cada registro executa quatro passos, imprimindo cada comando:

1. `registrar`: o `cliente` gera três pares de chaves (P-256 para o mTLS, Ed25519 para assinar, X25519 para acordo
   de chaves), grava as privadas num **único arquivo cifrado** (`chaves.enc`) e cria o CSR;
2. só o **CSR** vai à AC, que devolve o certificado (a chave privada nunca sai do `cliente`);
3. `instalar-certificado`: o `cliente` confere o certificado e a cadeia;
4. `publicar`: monta, assina e publica o pacote público (Ed25519 e X25519 públicas + certificado).

## Como usar

Os comandos do usuário rodam dentro do contêiner `cliente`. A senha vai pela variável `MENSAGEIRO_SENHA` (nunca
na linha de comando); sem ela, o programa pergunta.

```bash
CLI="docker compose exec -e MENSAGEIRO_SENHA cliente python mensageiro.py"

MENSAGEIRO_SENHA='<senha de alice>' $CLI diretorio --como alice        # lista quem publicou pacote
MENSAGEIRO_SENHA='<senha de alice>' $CLI enviar alice bruno "olá"       # cifra, assina e envia
MENSAGEIRO_SENHA='<senha de bruno>' $CLI receber bruno                 # verifica e lê a caixa de entrada
MENSAGEIRO_SENHA='<senha de bruno>' $CLI historico bruno               # mensagens guardadas (arquivo cifrado)
```

No primeiro envio a um destinatário, o cliente **fixa** o SHA-256 das chaves dele. Se elas mudarem depois, o envio
é interrompido com um alerta; só `enviar ... --aceitar-chave-nova` confirma a troca.

### Revogar um certificado

```bash
scripts/revogar.sh --usuario eva      # revoga pelo número de série, gera nova LCR e recarrega o nginx
```

### Ataques da Eva

`atacar` roda como Eva e imprime uma linha por cenário. Os cenários de mensagem usam também as senhas de Alice e
Bruno (só para montar a mensagem legítima e a visão da vítima).

```bash
MENSAGEIRO_SENHA='<senha de eva>' MENSAGEIRO_SENHA_ALICE='<senha de alice>' MENSAGEIRO_SENHA_BRUNO='<senha de bruno>' \
  docker compose exec -e MENSAGEIRO_SENHA -e MENSAGEIRO_SENHA_ALICE -e MENSAGEIRO_SENHA_BRUNO \
  cliente python mensageiro.py atacar redirecionar
# [ataque redirecionar] BLOQUEADO — destinatário não confere (...)
```

Cenários (um nome desconhecido lista os 10): `sem-certificado`, `ac-falsa`, `publicar-como-bruno`,
`ler-servidor`, `adulterar`, `redirecionar`, `repetir`, `falsificar`, `trocar-chave`, `revogado`. O `revogado`
exige que a Eva já tenha sido revogada (`scripts/revogar.sh --usuario eva`). Resultado: `BLOQUEADO` (código 0) ou
`FALHOU — NÃO BLOQUEADO` (código 1).

## Como testar

```bash
./testar.sh                     # recria a AC do zero, registra os três, troca mensagens e roda todos os ataques
./testar.sh --so AC_015_3       # só os testes cujo nome começa com o prefixo (não mexe no ambiente)
docker compose exec cliente python -m pytest -q     # testes unitários de cripto.py, pki.py e do CLI
```

`testar.sh` imprime `OK` ou `FALHOU` por teste e, no fim, `N/M testes aprovados`; sai com código diferente de zero
se algum falhar. Ele gera o `.env` se faltar e sobe o ambiente com `docker compose up -d`, e a primeira etapa é
`scripts/inicializar_pki.sh --recriar` (**apaga os dados dos volumes**).

Verificações rápidas do isolamento, do hospedeiro:

```bash
curl -sk -o /dev/null -w "%{http_code}\n" https://localhost:8443/saude   # 400: sem certificado de cliente
curl -s -m 3 http://localhost:8000/                                       # sem resposta: o servidor não está exposto
```

## Justificativas de projeto (Etapa 5)

O envelope enviado ao servidor é `{cabecalho: {versao, de, para, id, momento, efemera_pub, sal}, nonce, cifrado,
assinatura}`. Para enviar, o remetente gera uma X25519 **efêmera**, calcula o DH com a X25519 pública do
destinatário, deriva a chave por HKDF-SHA256, cifra com AES-256-GCM usando o **cabeçalho canônico como AAD** e
assina com Ed25519 o conjunto `cabecalho ‖ nonce ‖ cifrado`.

### Por que a X25519 é efêmera

Uma chave nova a cada mensagem faz com que cada mensagem tenha a **sua** chave AES. Se a chave de uma mensagem
vazar, as outras continuam protegidas. A privada efêmera existe só na memória do remetente e é descartada ao fim do
envio; o destinatário só precisa da parte pública, que viaja no cabeçalho. Por isso, mesmo quem obtiver depois a
chave X25519 de longo prazo de Bruno não reconstrói as chaves de mensagens passadas **sem** também ter o segredo
efêmero que o remetente descartou. Chave nova também significa que o mesmo texto enviado duas vezes gera envelopes
completamente diferentes, o que impede quem vê o servidor de reconhecer repetições.

### Por que o cabeçalho vai como AAD e não é cifrado

O servidor e o proxy precisam ler `de` e `para` para entregar o envelope e conferir o remetente contra o
certificado do mTLS; o destinatário precisa da efêmera pública e do sal **antes** de decifrar. Então o cabeçalho não
pode estar cifrado. Mas ele também não pode ficar sem proteção: como AAD do AES-GCM, ele entra no cálculo da
etiqueta de autenticação. Se alguém alterar um byte do cabeçalho (por exemplo, trocar o destinatário), a decifragem
falha, embora ele continue legível. O AAD "amarra" o cabeçalho ao texto cifrado. O cabeçalho é serializado em JSON
canônico (chaves ordenadas, sem espaços), para que os dois lados usem exatamente os mesmos bytes.

### Por que se assina o cifrado e não o texto claro

Assinando `cabecalho ‖ nonce ‖ cifrado`, o destinatário **verifica a assinatura antes de decifrar**. Isso evita
gastar processamento com envelopes falsos e evita criar um oráculo de erros de decifragem para um atacante que
manda envelopes forjados. Assinar o texto claro obrigaria a decifrar primeiro, e a assinatura não cobriria o
cabeçalho nem o nonce. Além disso, uma assinatura sobre o texto claro, publicada junto à mensagem, serviria de
prova do conteúdo para quem a visse, e o servidor não pode aprender nada do conteúdo. Assinando o cifrado, a
assinatura prova **quem enviou aquele envelope** (autoria e não repúdio) e que ele não foi alterado, sem revelar o
conteúdo.

### Por que remetente e destinatário entram no `info` da HKDF

O `info` é `mensageiro-v1|<remetente>|<destinatário>`. Isso faz a chave AES derivada valer **só para aquele par e
sentido**. Se um envelope for redirecionado a outra pessoa, ou se o campo `de`/`para` for trocado, a chave que o
outro lado derivar será diferente e a decifragem falha, mesmo que o atacante consiga refazer o resto. É uma
camada a mais, somada ao AAD e à assinatura, contra redirecionamento e contra reflexo de uma mensagem de Alice a
Bruno como se fosse de Bruno a Alice. O prefixo `mensageiro-v1` separa os domínios: a mesma chave não é reaproveitada
em outro protocolo ou versão.

## Limitação de metadados

**O servidor e o proxy continuam vendo os metadados:** remetente, destinatário, horário e tamanho aproximado de
cada mensagem. Só o **conteúdo** é protegido de ponta a ponta. Quem vê cada coisa:

| Quem | Vê |
|---|---|
| atacante na rede | horário e tamanho aproximados; **não** vê remetente, destinatário nem conteúdo (tudo vai dentro do TLS 1.3) |
| `proxy` e `servidor` | remetente, destinatário, horário e tamanho; **não** veem o conteúdo |
| Bruno (destinatário) | tudo da mensagem que recebeu |
| Eva, com certificado válido | só as próprias mensagens |

Esconder metadados exigiria outras técnicas (mixnets, preenchimento, entrega por terceiros) e está fora do escopo.

## Limites declarados

- Os segredos ficam em claro no `.env` (fora do Git) e aparecem em `docker inspect`; é um ambiente de laboratório,
  não de produção.
- Alice, Bruno e Eva usam o mesmo contêiner `cliente`, e o volume do servidor é montado nele (leitura e escrita)
  apenas para simular uma invasão ao servidor nos ataques.
- A LCR que o cliente obtém pelo servidor pode estar desatualizada por até 30 dias (validade da LCR da intermediária).
- O Python não garante apagar a chave derivada da memória: o programa a zera (`bytearray`), mas é melhor esforço.
- Ataques de canal lateral e o comprometimento do hospedeiro estão fora do que o projeto cobre.

## Estrutura do repositório

```
docker-compose.yml   os 4 serviços, rede, alias e volumes
ac/                  Dockerfile, configurações OpenSSL e scripts da AC (raiz, intermediária, emitir, revogar, LCR)
proxy/               nginx (TLS 1.3, mTLS, LCR)
servidor/            app.py (Flask) e requirements.txt
cliente/             mensageiro.py (CLI), cripto.py, pki.py, rede.py, ataques.py e tests/ (pytest)
scripts/             gerar_env.sh, inicializar_pki.sh, registrar_usuario.sh, emitir_*.sh, revogar.sh
testes/, testar.sh   testes de ponta a ponta
docs/                visão geral do enunciado e riscos confirmados
```

Chaves, senhas, certificados gerados, LCRs, `.env` e volumes não entram no repositório (ver `.gitignore`).
