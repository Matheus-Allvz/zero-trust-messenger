# Guia para gravar o vídeo de demonstração

> Para gravar, use `docs/roteiro-simples.md`. Este guia detalhado fica como referência.

Guia passo a passo para gravar o vídeo do Mensageiro Seguro (REQ-016, PDF §15). Todo comando aqui foi
**executado de fato, em sequência, num clone limpo**, e está registrado em `docs/ensaio-video-log.md` (T-027). Nada
foi acrescentado além do que está lá. As saídas mostradas são resumidas: números de série, impressões SHA-256,
horários e ids mudam a cada execução.

> **O que não aparece no vídeo não conta como entregue.** A avaliação considera o vídeo e o código. Cada bloco
> abaixo precisa estar na gravação, na ordem, com o comando rodando de verdade.

**Link do vídeo (a pessoa preenche):** `______________________________________`

**Onde publicar** (com permissão de visualização para quem tiver o link): YouTube como **não listado**, Google
Drive ou OneDrive. Confira abrindo o link numa janela anônima antes de entregar (AC-016.14, AC-017.7).

## Regras da gravação

1. **Duração total entre 10 e 15 minutos** (AC-016.1). A tabela de tempos abaixo soma cerca de 14 min já com as
   esperas cortadas; os tempos são estimativas (não foram medidos numa gravação real).
2. **Captura de tela com narração**; não precisa aparecer na câmera. Terminal com **fonte grande e legível**
   (AC-016.2), por exemplo ampliando a fonte até ler sem esforço no tamanho final do vídeo. Ferramentas sugeridas
   pelo enunciado: OBS, captura nativa do sistema ou gravação do Teams.
3. **Sem montar trechos de execuções diferentes** (AC-016.3). Pode cortar esperas (por exemplo, o `docker compose
   up --build` e o `./testar.sh`), mas cada comando mostrado precisa ter sido executado inteiro, na mesma
   execução, na ordem dos blocos. Se algo falhar no meio, **não emende**: veja "Se algo falhar" e recomece a
   gravação do estado limpo.
4. **Matrícula:** no bloco 1, **dizer a matrícula em voz alta** e mostrá-la no terminal pelo que o ambiente imprime
   (a AC raiz leva a matrícula no nome). **Não escreva a matrícula em arquivo versionado**: ela fica só no `.env`
   local.
5. **Senha:** nunca digite a senha na linha de comando nem a deixe aparecer na tela. Defina-a **antes de gravar**
   (veja "Preparação").

## Preparação antes de gravar

**Atalho:** no Git Bash, na pasta do projeto, `source scripts/preparar_terminal.sh` faz a preparação do terminal (caminhos sem
conversão, senha e função `cli`) de uma vez e termina com a linha "Terminal pronto". Use a mesma janela até o fim.

Feita uma vez, fora da gravação, e repetida a cada nova tentativa.

**Pré-requisitos no Windows** (ambiente do ensaio: Windows 11, Docker 29.7.2 com Docker Desktop, `docker compose`
v2):

- Docker Desktop **em execução**.
- **Git Bash** como terminal. Os scripts `.sh` e o `./testar.sh` exigem Git Bash (ou WSL). Os comandos
  `docker compose ...` no PowerShell não foram ensaiados (pendente).
- `openssl` e `curl` do Git for Windows (no ensaio: `openssl` 3.5.7, `curl` 8.21.0).
- Nos comandos com caminhos de dentro do contêiner (`/dados/...`, `/pki/...`) digitados à mão, execute **antes**,
  uma vez por terminal: `export MSYS_NO_PATHCONV=1`. Sem isso o Git Bash converte `/dados/alice` em
  `C:/Program Files/Git/dados/alice`. Os scripts do projeto já fazem isso sozinhos.

**Matrícula real no `.env`.** O ensaio usou o valor provisório do `gerar_env.sh`. Para gravar, gere o `.env` com
`MATRICULA=<sua> scripts/gerar_env.sh` (bloco 2) e **confira abrindo o `.env`** que `MATRICULA` é a sua e não o
valor provisório de que o script avisa: a AC raiz é criada com ela (`CN=AC Raiz Mensageiro <matrícula>`) e não dá
para trocá-la depois sem recriar a AC. Não escreva o número em nenhum arquivo versionado.

**Estado limpo** (clone novo, sem `.env`, sem volumes do projeto, sem a rede `mensageiro`, porta 8443 livre):

```
$ docker ps -a --format '{{.Names}} {{.Ports}}'      # procurar quem usa 8443
$ docker network ls --format '{{.Name}}' | grep -x mensageiro
```

Se houver uma pilha antiga usando a 8443 ou a rede `mensageiro`, derrube-a antes (no ensaio:
`docker compose -p <projeto-antigo> down -v`) e confira de novo: nenhum contêiner com 8443 e a rede inexistente.

**Senha (antes de gravar, no mesmo terminal em que vai gravar).** O `getpass` do programa não funciona com
`docker compose exec -T`, então use a variável de ambiente, lida sem eco:

```
$ read -rs MENSAGEIRO_SENHA && export MENSAGEIRO_SENHA
```

(O `read -rs` é só o jeito de definir a variável sem que a senha apareça na tela ou no histórico; o ensaio
exportou `MENSAGEIRO_SENHA` e não registrou como ela foi digitada. Ele roda antes de gravar, não faz parte dos
comandos mostrados no vídeo.)

No ensaio, Alice, Bruno e Eva usaram a mesma senha descartável (uma variável só). Para o bloco 7, exporte também
`MENSAGEIRO_SENHA_ALICE` e `MENSAGEIRO_SENHA_BRUNO` (as senhas das vítimas, usadas pelos cenários de mensagem); a
`MENSAGEIRO_SENHA` é a da Eva. Como as variáveis só existem no terminal onde foram definidas, grave **nesse mesmo
terminal**.

**Arquivo auxiliar do bloco 4:** crie fora do repositório um arquivo `b4_ac.sh` com o conteúdo do bloco 4
(abaixo).

## Tabela de blocos, tempos e critérios

| # | Bloco | Etapa | Tempo estimado | AC |
|---|---|---|---|---|
| 1 | Apresentação | E1 | 1:00 (máx.) | AC-016.4 |
| 2 | Subida | E1 | 1:00 | AC-016.5 |
| 3 | AC | E2 | 1:30 | AC-016.6 |
| 4 | HTTPS/mTLS | E3 | 1:30 | AC-016.7 |
| 5 | Registro | E4 | 1:30 | AC-016.8 |
| 6 | Mensagens | E5/E6 | 1:30 | AC-016.9 |
| 7 | Ataques | E7 | 2:30 | AC-016.10 |
| 8 | Revogação | E2/E3/E7 | 1:00 | AC-016.11 |
| 9 | Testes | E8 | 1:00 (com a espera cortada) | AC-016.12 |
| 10 | Código | E5/E6 | 1:30 | AC-016.13 |
| | **Total** | | **≈ 14:00** | AC-016.1 |

Ordem a gravar: **1 a 9 na sequência e o 10 por último** (só leitura). O bloco 9 apaga o estado dos blocos 5 a 8
(ele recria a AC e registra os usuários de novo); por isso fica depois deles.

---

## Bloco 1 — Apresentação (≤ 1 min) — AC-016.4

- **Onde:** hospedeiro, Git Bash, raiz do clone.
- **Quando:** clone novo, nada no ar.
- **Comandos:**

```
$ ls
$ head -30 docker-compose.yml
```

- **Saída esperada:** `ls` lista `CONTRIBUTING.md  README.md  ac  cliente  docker-compose.yml  docs  proxy  scripts
  servidor  testar.sh  testes`. O `head` mostra o cabeçalho (4 serviços na rede `mensageiro`; só o `proxy`
  publica porta) e os serviços; no `proxy`, `ports: "${PORTA_PROXY:-8443}:8443"` e `aliases: [mensageiro.lab]`; no
  `servidor`, `expose 8000`. Mostre o arquivo **inteiro** (rolando no editor, por exemplo), não só as 30 linhas.
- **Narrar:** seu nome; **diga a matrícula**; os 4 serviços (`ac`, `proxy`, `servidor`, `cliente`); só o `proxy`
  publica porta (8443), o `servidor` só expõe na rede interna; duas camadas independentes (transporte TLS 1.3 +
  mTLS; mensagem cifrada de ponta a ponta e assinada).

## Bloco 2 — Subida a partir de estado limpo — AC-016.5

- **Onde:** hospedeiro, Git Bash, raiz do clone.
- **Quando:** sem `.env`; Docker Desktop em execução; 8443 livre.
- **Comandos:**

```
$ MATRICULA=<sua> scripts/gerar_env.sh
$ docker compose up -d --build
$ docker compose ps
```

- **Como:** o `gerar_env.sh` cria o `.env` com segredos aleatórios (`openssl rand`) e não sobrescreve um `.env`
  existente. Sem `MATRICULA=...` ele usa um valor provisório e avisa (no ensaio foi o caso). Para a gravação, use
  `MATRICULA=<sua> scripts/gerar_env.sh`, mas **não escreva o valor** em nenhum arquivo versionado.
- **Saída esperada:** `.env criado (fora do Git).`; quatro linhas `Container ... Started`; no `ps`, os quatro
  serviços `Up`; só o `proxy` com `0.0.0.0:8443->8443/tcp`; o `servidor` mostra apenas `8000/tcp` (exposto, não
  publicado).
- **Tempo:** o `up --build` do ensaio rodou com camadas em cache e **não foi medido**; sem cache, a primeira
  construção baixa as imagens base e demora mais (pendente — a pessoa mede ao ensaiar). Corte a espera na edição.
- **Narrar:** o `.env` fica fora do Git; a porta publicada é só a do `proxy`; o `servidor` não é alcançável do
  hospedeiro.

## Bloco 3 — AC: raiz, intermediária e certificado de usuário — AC-016.6

- **Onde:** hospedeiro (o script) e dentro do serviço `ac` (`docker compose exec -T ac ...`).
- **Quando:** pilha no ar (bloco 2); PKI ainda não criada.
- **Comando de criação:**

```
$ scripts/inicializar_pki.sh
```

- **Saída esperada** (resumida): `== AC raiz`, `== AC intermediária, LCRs e cadeia`, `verify OK` duas vezes,
  `PKI pronta: raiz com serial=...`, `emitido: servidor mensageiro.lab, serial ..., 90 dias, SAN DNS:mensageiro.lab`,
  `/proxy/dados/fullchain.pem: OK`, `fullchain.pem entregue ao proxy`. Levou cerca de 7 s no ensaio. O script chama
  `criar_raiz.sh` e `criar_intermediaria.sh` no `ac`; o proxy (que gerou chave cifrada e CSR ao subir) recebe o
  `fullchain.pem`.
- **Para mostrar o conteúdo:**

```
$ docker compose exec -T ac sh -c 'openssl x509 -in /pki/raiz.pem -noout -text | grep -E "Subject:|Issuer:|Not Before|Not After|Public-Key|ASN1 OID|CA:|Certificate Sign|Signature Algorithm" | sort -u'
$ docker compose exec -T ac sh -c 'openssl x509 -in /pki/intermediaria.pem -noout -text | grep -E "Subject:|Issuer:|Not After|ASN1 OID|CA:|pathlen|Signature Algorithm" | sort -u'
$ docker compose exec -T ac ls /pki
$ docker compose exec -T ac sh -c 'for f in /ac/dados/raiz/*.key /ac/dados/inter/*.key; do echo "$f: $(head -1 $f)"; done'
$ docker compose exec -T ac sh -c 'grep -c "BEGIN X509 CRL" /pki/crl.pem'
```

- **Saída esperada:** raiz com ECDSA P-384 (`secp384r1`, 384 bit), `CA:TRUE`, `Certificate Sign, CRL Sign`,
  validade de 10 anos, `Subject` igual a `Issuer` (autoassinada) com `CN=AC Raiz Mensageiro <matrícula>`;
  intermediária com P-256 (`prime256v1`), `CA:TRUE, pathlen:0`, emitida pela raiz; `ls /pki` mostra
  `acs-confiaveis.pem  crl.pem  intermediaria.pem  raiz.pem`; a primeira linha de cada `.key` é um cabeçalho PEM
  **cifrado** (`BEGIN ENCRYPTED ...`, PKCS#8), isto é, protegido por senha; o `grep -c` das LCRs dá `2`.
- **Narrar:** a raiz só assina a intermediária (e a LCR da raiz, uma vez); a intermediária emite os certificados
  rotineiros e tem `pathlen:0`; as chaves da AC ficam em disco **cifradas com senha**; o certificado do servidor
  tem SAN `mensageiro.lab` e 90 dias.
- **`openssl x509 -text` de um certificado de usuário (AC-016.6):** nesta ordem do PDF, ainda não existe usuário.
  O comando fica no **fim do bloco 5** (seção "Certificado de usuário"); diga na narração que ele completa a parte
  da AC.
- **Nota — alternativa:** se preferir mostrar o certificado de usuário dentro do bloco 3, registre Alice antes
  (`scripts/registrar_usuario.sh alice`, bloco 5) e rode o `x509 -text` aqui; depois siga para o bloco 4 e retome o
  registro de Bruno e Eva. É a escolha descrita em D6 do log; o ensaio seguiu a ordem do PDF com o contorno acima
  (certificado temporário no bloco 4 e `x509 -text` no bloco 5). Seja qual for a ordem, o comando precisa aparecer
  no vídeo.

## Bloco 4 — HTTPS/mTLS — AC-016.7

- **Onde:** dentro do serviço `ac` (tem `openssl` e resolve o alias `mensageiro.lab`). O `curl` do hospedeiro é
  opcional (veja abaixo).
- **Quando:** PKI pronta (bloco 3), proxy com o `fullchain.pem`.
- **Comando:**

```
$ docker compose exec -T ac sh < b4_ac.sh
```

- **Conteúdo do `b4_ac.sh`** (versão **filtrada**, enviada ao `sh` do contêiner pela entrada padrão). Os `grep`
  deixam só o essencial: sem eles cada `s_client` despeja cerca de 100 linhas, ilegíveis no vídeo. O script
  imprime um título `== N) ...` antes de cada passo.

```sh
REQ='GET /saude HTTP/1.1\r\nHost: mensageiro.lab\r\nConnection: close\r\n\r\n'
SC="openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab -CAfile /pki/raiz.pem"
echo "== 1) sem certificado de cliente (esperado: HTTP 400)"
(printf "$REQ"; sleep 2) | $SC -tls1_3 -quiet -ign_eof 2>&1 | grep -E "^depth=|HTTP/1.1|400 No required"
echo "== 2) versao do TLS e cadeia do servidor (esperado: TLSv1.3, 3 niveis, Verification: OK)"
printf '' | $SC 2>&1 | grep -E "^ *[0-9] s:|New, |Verification"
echo "== 3) TLS 1.2 (esperado: recusado)"
printf '' | $SC -tls1_2 2>&1 | grep -E "alert protocol version|New, "
d=$(mktemp -d)
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout $d/u.key -out $d/u.csr -subj "/C=BR/O=Rede Cerrado Saude/CN=alice" 2>/dev/null
/ac/scripts/emitir.sh usuario alice < $d/u.csr > $d/u.crt 2>/dev/null
echo "== 4) com certificado de cliente (esperado: HTTP 200)"
(printf "$REQ"; sleep 2) | $SC -tls1_3 -cert $d/u.crt -key $d/u.key -quiet -ign_eof 2>&1 | grep -E "HTTP/1.1|status"
rm -rf $d
```

- **Saída esperada** (conferida executando este script numa pilha própria; cerca de 20 linhas ao todo):

```
== 1) sem certificado de cliente (esperado: HTTP 400)
depth=2 ... CN = AC Raiz Mensageiro <matrícula>
depth=1 ... CN = AC Intermediaria Mensageiro
depth=0 ... CN = mensageiro.lab
HTTP/1.1 400 Bad Request
<head><title>400 No required SSL certificate was sent</title></head>
== 2) versao do TLS e cadeia do servidor (esperado: TLSv1.3, 3 niveis, Verification: OK)
 0 s:... CN = mensageiro.lab
 1 s:... CN = AC Intermediaria Mensageiro
Verification: OK
New, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384
== 3) TLS 1.2 (esperado: recusado)
<id>:error:0A00042E:SSL routines:ssl3_read_bytes:tlsv1 alert protocol version:...:SSL alert number 70
New, (NONE), Cipher is (NONE)
== 4) com certificado de cliente (esperado: HTTP 200)
HTTP/1.1 200 OK
{"status": "ok"}
```

  Pontos a mostrar: protocolo **TLSv1.3**; cadeia de **3 níveis** (a raiz `depth=2` é a âncora local; o servidor
  envia a folha e a intermediária) com `Verification: OK`; **HTTP 400** sem certificado; **recusa do TLS 1.2**
  (`New, (NONE)`); **HTTP 200** com certificado. O filtro esconde o cabeçalho `Server: nginx`; se quiser mostrá-lo,
  troque o `grep` do passo 1 por `grep -E "^depth=|HTTP/1.1|Server:|400 No required"`.
- **Narrar:** o handshake TLS 1.3 completa e o nginx responde **400** a quem não apresenta certificado (isso
  conta como recusado); só TLS 1.3 é aceito; a cadeia tem três níveis; o certificado do passo 4 é **temporário**
  de "alice", emitido só para esta prova e descartado no `rm -rf` (o registro de verdade é o bloco 5); o
  `emitir.sh` aceita porque o CSR traz só o nome.
- **Variante do hospedeiro (opcional, executada no ensaio):**

```
$ docker compose cp ac:/pki/raiz.pem <pasta>/raiz.pem
$ curl -sS -m 10 --ssl-no-revoke --resolve mensageiro.lab:8443:127.0.0.1 --cacert <pasta>/raiz.pem -i https://mensageiro.lab:8443/saude
```

  Resultado: `HTTP/1.1 400 Bad Request`, `Server: nginx`. Sem `--ssl-no-revoke` o `curl` do Windows (Schannel) falha
  antes, com `schannel: the revocation status is unknown`. Com certificado de cliente o `curl` do Windows **não
  foi usado** (o Schannel pede PKCS#12): para o caso "aceito", use o `s_client` do `ac`.

## Bloco 5 — Registro de Alice e Bruno; arquivo de chaves cifrado — AC-016.8

- **Onde:** hospedeiro (script) → executa `docker compose exec` no `cliente` e no `ac`.
- **Quando:** PKI pronta e `proxy` no ar; `MENSAGEIRO_SENHA` exportada.
- **Comandos:**

```
$ scripts/registrar_usuario.sh alice
$ scripts/registrar_usuario.sh bruno
$ scripts/registrar_usuario.sh eva
```

- **Saída esperada** (por usuário; o script imprime cada comando que executa): `registrado: alice` com o caminho de
  `chaves.enc` (cifradas) e de `csr.pem` ("só o DN, sem chave privada"); depois `emitido: usuario alice, serial
  ..., 365 dias, SAN email:alice@cerradosaude.lab`; `certificado instalado: alice (serial ..., válido até
  ...)`; `pacote publicado: alice`. Bruno e Eva repetem a saída.
- **Eva precisa estar registrada agora**, mesmo que o bloco 5 só cite Alice e Bruno: os ataques do bloco 7 rodam
  como Eva e falham sem ela (D7 do log).
- **Arquivo de chaves e diretório:**

```
$ docker compose exec -T cliente ls -l /dados/alice
$ docker compose exec -T cliente python -I -c '
d=open("/dados/alice/chaves.enc","rb").read()
print("tamanho:",len(d),"bytes; versao(1o byte):",d[0]); print("primeiros 48 bytes:",d[:48].hex())
for t in (b"PRIVATE",b"p256",b"ed25519",b"x25519",b"alice",b"BEGIN"): print("contem",t,":",t in d)'
$ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py diretorio --como alice
```

- **Saída esperada:** `ls -l`: `certificado.pem`, `chaves.enc` (modo `-rw-------`, cerca de 393 B), `confianca`,
  `csr.pem`, `mensageiro.log`; o Python mostra `versao(1o byte): 1`, bytes em hexa ilegíveis e `contem ... :
  False` para `PRIVATE`, `p256`, `ed25519`, `x25519`, `alice` e `BEGIN`; o diretório lista `alice`, `bruno`,
  `eva`.
- **Narrar:** só o **CSR** vai à AC, a chave privada nasce e fica no `cliente`; as três privadas (P-256 para o
  mTLS, Ed25519 para assinar, X25519 para acordo de chaves) ficam num único arquivo cifrado com senha (scrypt +
  AES-256-GCM); o arquivo não tem trecho legível; o pacote público é assinado e publicado.
- **Certificado de usuário** (o `openssl x509 -text` do bloco 3, AC-016.6): `<SERIAL>` é o número impresso na
  linha `emitido: usuario alice, serial ...` do registro.

```
$ docker compose exec -T ac sh -c 'openssl x509 -in /ac/dados/inter/emitidos/<SERIAL>.pem -noout -text | grep -E "Issuer:|Subject:|Not Before|Not After|ASN1 OID|CA:|Key Usage|TLS Web|email:|Signature Algorithm" | sort -u'
```

  Saída: `Subject: C=BR, O=Rede Cerrado Saude, CN=alice`, `Issuer: CN=AC Intermediaria Mensageiro`, `CA:FALSE`,
  `Extended Key Usage: TLS Web Client Authentication`, `email:alice@cerradosaude.lab`, P-256, 365 dias,
  `ecdsa-with-SHA256`. Narre: CN = identificador do usuário, só `clientAuth`, e-mail no SAN.

## Bloco 6 — Mensagens — AC-016.9

- **Onde:** hospedeiro → `docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py <comando>`.
- **Quando:** alice, bruno e eva registrados (bloco 5); `MENSAGEIRO_SENHA` exportada.
- **Comandos, na ordem:**

```
$ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py enviar alice bruno "Oi Bruno, reuniao as 15h na sala azul"
$ docker compose exec -T cliente ls -R /simulacao/servidor/caixas
$ docker compose exec -T cliente sh -c 'cat /simulacao/servidor/caixas/bruno/*.json | cut -c1-400'
$ docker compose exec -T cliente grep -rlF "reuniao" /simulacao/servidor ; echo "código do grep: $?"
$ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py receber bruno
$ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py enviar bruno alice "Combinado, Alice. Levo os relatorios"
$ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py receber alice
$ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py historico alice
```

- **Saída esperada:**
  1. `primeiro contato com bruno: chaves fixadas (SHA-256 <64 hexa>)` e `mensagem enviada: alice -> bruno (id
     <32 hexa>)`;
  2. `ls -R`: `/simulacao/servidor/caixas/bruno:` com um arquivo `<32 hexa>.json`;
  3. o envelope no servidor: JSON com `cabecalho` (`de`, `para`, `id`, `momento`, `efemera_pub`, `sal`,
     `versao`), `assinatura` e `cifrado` em Base64 **ilegível**; o texto não aparece;
  4. `código do grep: 1` (nenhum arquivo do servidor contém o texto);
  5. `[<data> UTC] alice: Oi Bruno, reuniao as 15h na sala azul` e `1 aceita(s), 0 descartada(s)`;
  6. `mensagem enviada: bruno -> alice (id ...)`;
  7. `[...] bruno: Combinado, Alice. Levo os relatorios` e `1 aceita(s), 0 descartada(s)`;
  8. o histórico de Alice mostra a resposta de Bruno.
- **Narrar:** o cliente valida o pacote do destinatário e fixa as chaves no primeiro contato; X25519 efêmera,
  HKDF, AES-256-GCM e assinatura Ed25519; o **cabeçalho aparece em claro** no servidor (é o AAD): só o texto é
  cifrado, e isso é a **limitação de metadados** (remetente, destinatário, horário e tamanho visíveis ao servidor);
  o servidor nunca vê o texto (o `grep` não acha nada).

## Bloco 7 — Ataques (cenários 1 a 9) — AC-016.10

- **Onde:** hospedeiro → `docker compose exec` no `cliente`; o comando roda **como Eva**.
- **Quando:** alice, bruno e eva registrados; Eva com certificado **ainda válido** (a revogação é o bloco 8);
  `MENSAGEIRO_SENHA` (Eva), `MENSAGEIRO_SENHA_ALICE` e `MENSAGEIRO_SENHA_BRUNO` exportadas.
- **Forma do comando** (um por cenário):

```
$ docker compose exec -T -e MENSAGEIRO_SENHA -e MENSAGEIRO_SENHA_ALICE -e MENSAGEIRO_SENHA_BRUNO cliente python mensageiro.py atacar <cenário>
```

- **Cenários, nesta ordem, com o que narrar** (cada um termina com `[ataque <cenário>] BLOQUEADO — ...` e código
  0):

| Cenário | Saída esperada (resumo) | Mecanismo a comentar |
|---|---|---|
| `sem-certificado` | o proxy recusou: HTTP 400 do nginx (`No required SSL certificate was sent`) | `ssl_verify_client on` (mTLS) |
| `ac-falsa` | o proxy recusou o certificado `alice` emitido por AC falsa: HTTP 400 (`The SSL certificate error`) | o nginx só confia na AC do projeto |
| `publicar-como-bruno` | o servidor recusou (403 `id_diferente_do_cn`): o CN é eva, não bruno; o pacote de bruno ficou intacto | CN do certificado = id do pacote |
| `ler-servidor` | Eva leu os 4 arquivos do servidor (envelope incluído) e não achou o texto-isca em UTF-8 nem em Base64, nem chave privada | cifragem de ponta a ponta |
| `adulterar` | Bruno recusou as duas adulterações por assinatura inválida (1 bit do cifrado; sal do cabeçalho trocado) | assinatura + GCM/AAD |
| `redirecionar` | destinatário não confere (verificação 1); com `para=eva`, o cliente de Eva recusa por assinatura inválida (verificação 3) | verificação do destinatário + AAD + assinatura + `info` da HKDF |
| `repetir` | Bruno aceitou a original e recusou a cópia como repetida: o id do cabeçalho (assinado) já estava no estado cifrado | registro local de ids (verificação 5) |
| `falsificar` | o servidor recusou o POST (403 `remetente_diferente_do_cn`); colocado direto no volume, Bruno recusou por assinatura inválida | CN = remetente + assinatura Ed25519 |
| `trocar-chave` | o cliente de Alice alertou chave alterada e interrompeu o envio (sem `--aceitar-chave-nova`); pacote original restaurado | fixação de chaves (TOFU) |

- O décimo cenário, `revogado`, está no **bloco 8**; diga isso na narração para cobrir os 10 da Etapa 7.
- **Opcional (executado no ensaio):** cenário desconhecido, para mostrar a lista numerada dos 10 cenários:

```
$ docker compose exec -T -e MENSAGEIRO_SENHA -e MENSAGEIRO_SENHA_ALICE -e MENSAGEIRO_SENHA_BRUNO cliente python mensageiro.py atacar cenario-inexistente
```

  Saída: `cenário desconhecido: 'cenario-inexistente'. Cenários válidos:` e a lista de 1 a 10 (código 2).
- Para os cenários que exigem privilégio de servidor, o comando acessa o volume do servidor (`/simulacao/servidor`)
  diretamente, simulando a invasão: avise isso na narração. Com 9 cenários em ≈ 2:30, comente cada mecanismo em
  uma frase.

## Bloco 8 — Revogação (Eva) e nova tentativa — AC-016.11

- **Onde:** hospedeiro (`scripts/revogar.sh`) e `cliente` (`atacar revogado`).
- **Quando:** depois do bloco 7; Eva ainda válida.
- **Comandos:**

```
$ scripts/revogar.sh --usuario eva
$ docker compose exec -T -e MENSAGEIRO_SENHA -e MENSAGEIRO_SENHA_ALICE -e MENSAGEIRO_SENHA_BRUNO cliente python mensageiro.py atacar revogado
```

- **Saída esperada:** `revogado: serial <serial de eva> (keyCompromise).`; `crl.pem atualizado (LCR da raiz + LCR
  da intermediária).`; `proxy recarregado com a nova LCR.`; depois `[ataque revogado] BLOQUEADO — o proxy recusou
  o certificado revogado de eva pela LCR: HTTP 400 do nginx (The SSL certificate error); serial <serial> consta da
  LCR`.
- **Para mostrar o serial na LCR da intermediária:**

```
$ docker compose exec -T ac sh -c "awk '/BEGIN X509 CRL/{n++} n==2' /pki/crl.pem | openssl crl -noout -text | grep -E 'Issuer|Serial Number|Key Compromise|Next Update'"
```

  Saída: `Issuer: ... CN=AC Intermediaria Mensageiro`, `Serial Number: <serial de eva>`, `Key Compromise`, `Next
  Update: ...`. O `openssl crl -in /pki/crl.pem` direto mostra só a **primeira** LCR do arquivo (a da raiz, vazia);
  a revogação da Eva está na segunda, por isso o `awk` (D5 do log).
- **Narrar:** a revogação é por número de série; o script gera nova LCR e **recarrega o nginx** (sem o reload o
  certificado revogado continuaria aceito); a mesma Eva que conectava antes agora é recusada pela LCR.

## Bloco 9 — Testes (`./testar.sh` completo) — AC-016.12

- **Onde:** hospedeiro, Git Bash, raiz do clone.
- **Quando:** pilha no ar. **Atenção:** a execução completa **recria a AC do zero** (`inicializar_pki.sh
  --recriar`) e registra de novo alice, bruno e eva; o estado dos blocos 5 a 8 é apagado. Por isso este bloco vem
  depois deles e os blocos 5 a 8 não podem ser repetidos sem recriar o ambiente (D9 do log).
- **Comando:**

```
$ ./testar.sh
```

- **Saída esperada:** `== Preparação ==` com `OK AC_015_1_recria_a_ac_do_zero_no_inicio`; depois os grupos
  Ambiente, PKI, Transporte, Servidor direto, Registro, Mensagens, Fluxo completo e Ataques; cada teste imprime
  `OK <nome>` ou `FALHOU <nome>`; no fim `93/93 testes aprovados` (o total `N/N` pode mudar com o código) e saída
  0. No grupo Ataques, os 10 cenários rodam em ordem, a Eva é revogada antes do último, e o grupo termina com
  `AC_015_4_script_executa_os_10_cenarios_da_etapa_7_na_ordem`. Nenhum `FALHOU`.
- **Duração:** 464 s (7 min 44 s) no ensaio. Pode cortar a espera na edição, mas o comando é executado inteiro e a
  tela final com o total aprovado precisa aparecer.
- **Narrar:** o script recria a AC do zero, registra os três usuários, troca mensagens nos dois sentidos e
  executa todos os cenários; o total no fim.

## Bloco 10 — Código: envio e recebimento em `cripto.py` — AC-016.13

- **Onde:** hospedeiro, num editor ou com `sed`/`grep -n`, só leitura.
- **Quando:** qualquer momento; grave por último.
- **Comandos:**

```
$ grep -n "^def montar_envelope\|^def abrir_envelope\|^def derivar_chave_mensagem\|^def info_hkdf\|^def verificar_assinaturas_pacote" cliente/cripto.py
$ wc -l cliente/cripto.py
$ sed -n 358,430p cliente/cripto.py
$ sed -n 475,539p cliente/cripto.py
```

- **Saída esperada** (no ensaio, `cripto.py` com 539 linhas): `verificar_assinaturas_pacote` na linha 312,
  `info_hkdf` na 358, `derivar_chave_mensagem` na 362, `montar_envelope` na 367, `abrir_envelope` na 475. Os
  números de linha podem mudar se `cripto.py` mudar: confira o `grep -n` e ajuste os intervalos do `sed`.
- **Narrar (apontando as linhas):**
  - `montar_envelope`: X25519 **efêmera nova a cada envio**; sal aleatório de 16 B; HKDF-SHA256 com `info =
    mensageiro-v1|<de>|<para>`; nonce de 12 B; AES-256-GCM com o **cabeçalho canônico como AAD**; assinatura
    Ed25519 sobre `cabeçalho ‖ nonce ‖ cifrado`; a chave derivada é zerada no `finally`;
  - `abrir_envelope`: verificações em ordem (forma, destinatário, pacote do remetente e chave fixada,
    **assinatura antes de decifrar**, janela de tempo, repetição, decifragem); o estado só muda depois de todas
    passarem.

---

## Se algo falhar no meio

- **Não emende trechos.** Pare, corrija e **recomece a gravação do estado limpo** (nova pasta ou `docker compose
  down -v` e `.env` novo), porque o bloco 9 e os repetidos alteram o estado e emendar execuções diferentes quebra
  a regra do AC-016.3.
- **A porta 8443 está ocupada** (a subida falha na publicação): derrube a pilha antiga com `docker compose -p
  <projeto-antigo> down -v` e confira `docker ps` e a rede `mensageiro` (D2 do log).
- **Caminho virando `C:/Program Files/Git/...`:** faltou `export MSYS_NO_PATHCONV=1` nesse terminal (D3).
- **`curl` do Windows com `schannel: the revocation status is unknown`:** use `--ssl-no-revoke` ou o `s_client` do
  `ac` (D4).
- **Um ataque da Eva falha antes de começar:** confira se Eva foi registrada (bloco 5) e se as três variáveis de
  senha estão exportadas neste terminal (D7 e D8).

## Checklist final antes de entregar

- [ ] 10 blocos, na ordem, cada um com o comando rodando (AC-016.4 a AC-016.13).
- [ ] Duração entre 10 e 15 minutos (AC-016.1); fonte legível e narração (AC-016.2).
- [ ] Nenhum trecho montado de execuções diferentes (AC-016.3).
- [ ] Matrícula dita no bloco 1; nenhuma matrícula, senha ou chave escrita em arquivo do repositório.
- [ ] `openssl x509 -text` de um certificado de usuário aparece no vídeo (AC-016.6).
- [ ] **A pessoa confere** (não verificadas pelo ensaio): (a) a senha é digitada por `read -rs`, sem aparecer na
      tela; (b) o `.env` tem a **matrícula real**, e não o valor provisório; (c) o tempo do `docker compose up -d
      --build` **sem cache** de imagens; (d) os comandos `docker compose ...` no PowerShell (os scripts `.sh`
      exigem Git Bash ou WSL); (e) a gravação em si e a duração final de 10 a 15 minutos.
- [ ] Vídeo publicado como YouTube não listado, Google Drive ou OneDrive, com permissão de visualização; link
      conferido em janela anônima e colado no campo **Link do vídeo** acima e na entrega (AC-016.14, AC-017.7).

## Pendências declaradas (herdadas do log)

- O tempo do `docker compose up -d --build` sem cache de imagens não foi medido.
- Os comandos `docker compose ...` no PowerShell não foram executados (os scripts `.sh` exigem Git Bash ou WSL).
- A gravação em si não foi feita; os tempos por bloco são estimativas.
- O PDF não foi lido na T-027 (D1): os blocos vêm de `docs/visao-geral.md` e do TDD; confira contra o PDF §15 antes
  de gravar.
