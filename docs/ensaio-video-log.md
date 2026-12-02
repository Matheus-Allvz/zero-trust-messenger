# Ensaio executado do vídeo (T-027)

Registro dos comandos dos 10 blocos do roteiro do vídeo (PDF §15, resumido em `docs/visao-geral.md` §2.4 e
no TDD §6.2), **executados de fato, em sequência, uma única vez**, num clone limpo. Cada comando traz ONDE roda,
QUANDO (pré-condição), COMO (sintaxe, variáveis, senha) e a saída real resumida. Erros e contornos estão no
fim. Este arquivo é a base do `docs/guia-video.md` (T-023): nada deve entrar no guia que não esteja aqui.

Sem segredos, chaves, senhas nem matrícula: a senha aparece como `<senha>` e a matrícula como a reserva do
projeto (ver "Matrícula" abaixo). Números de série, impressões SHA-256 e horários mudam a cada execução.

## Ambiente do ensaio

| Item | Valor |
|---|---|
| Data | 2026-12-02 |
| Máquina | Windows 11, Docker 29.7.2 (Docker Desktop), `docker compose` v2 |
| Shell | Git Bash (bash) no hospedeiro; `openssl` 3.5.7 e `curl` 8.21.0 (Schannel) do Git for Windows |
| Código | clone novo da branch `etapa-8-testes`, commit `ceb4271` (contém as Etapas 1 a 7, os 10 ataques e o `testar.sh` completo; push feito em `origin/etapa-8-testes`) |
| Estado inicial | pasta nova sem `.env`, sem volumes do projeto, sem rede `mensageiro`, porta 8443 livre (conferido) |
| Pilha | oficial: rede `mensageiro`, porta publicada `8443`, sem variáveis de agente (nome do projeto = nome da pasta, `zt-ensaio`) |
| Matrícula | não informada: o `scripts/gerar_env.sh` usou a reserva `000000` e avisou. No vídeo, gerar com `MATRICULA=<sua> scripts/gerar_env.sh` e **dizer** a matrícula (não escrevê-la em arquivo) |
| Senha dos usuários | uma senha aleatória descartável, exportada em `MENSAGEIRO_SENHA` (e nas duas variáveis das vítimas, bloco 7); igual para alice, bruno e eva só no ensaio. Nunca aparece neste arquivo |

Convenção do log: `$ comando` é o que foi digitado, na raiz do clone, no Git Bash. Nos comandos com caminhos
dentro do contêiner (`/dados/...`, `/pki/...`) foi exportado antes `export MSYS_NO_PATHCONV=1` (ver D3).

### Pré-condição antes de gravar (executada)

```
$ docker ps -a --format '{{.Names}} {{.Ports}}'      # procurar quem usa 8443
$ docker network ls --format '{{.Name}}' | grep -x mensageiro
```
Havia uma pilha antiga (projeto `criptorafia-projetofinal`) com a 8443 publicada. Foi derrubada com
`docker compose -p criptorafia-projetofinal down -v`. Depois: nenhum contêiner com 8443, rede `mensageiro` inexistente.

## Bloco 1 — Apresentação (≤ 1 min)

| ONDE | Hospedeiro, Git Bash, raiz do clone |
|---|---|
| QUANDO | clone novo, nada no ar |

```
$ ls
CONTRIBUTING.md  ac  cliente  docker-compose.yml  docs  proxy  scripts  servidor  testar.sh  testes
$ head -30 docker-compose.yml            # (o vídeo mostra o arquivo inteiro; aqui as 30 primeiras linhas)
# Mensageiro Seguro: 4 serviços na rede "mensageiro".
# Só o proxy publica porta (PORTA_PROXY, padrão 8443); o servidor usa apenas "expose".
services:
  ac: ...   proxy: ... ports: "${PORTA_PROXY:-8443}:8443", aliases: [mensageiro.lab]   (servidor: expose 8000)
```
Dizer: nome, matrícula, os 4 serviços (`ac`, `proxy`, `servidor`, `cliente`), só o `proxy` publica porta.

## Bloco 2 — Subida a partir de estado limpo

| ONDE | Hospedeiro, Git Bash, raiz do clone |
|---|---|
| QUANDO | sem `.env`; Docker Desktop em execução; 8443 livre |

```
$ scripts/gerar_env.sh
[PREMISSA] MATRICULA não informada: usando 000000. Rode 'MATRICULA=<sua> scripts/gerar_env.sh' para usar a sua.
.env criado (fora do Git).                                                  rc=0
$ docker compose up -d --build
 Container zt-ensaio-proxy-1 Started  /  -ac-1 Started  /  -servidor-1 Started  /  -cliente-1 Started   rc=0
$ docker compose ps
zt-ensaio-ac-1        "sleep infinity"          Up
zt-ensaio-cliente-1   "sleep infinity"          Up
zt-ensaio-proxy-1     "/proxy/entrypoint.sh"    Up   0.0.0.0:8443->8443/tcp, [::]:8443->8443/tcp
zt-ensaio-servidor-1  "gunicorn --workers …"    Up   8000/tcp
```
- COMO: `gerar_env.sh` cria o `.env` (segredos com `openssl rand`) e não sobrescreve um existente. Só a 8443 do
  `proxy` é publicada; o `servidor` mostra apenas `8000/tcp` (exposto, não publicado).
- O tempo do `up --build` **não foi medido**: as camadas já estavam em cache de execuções anteriores. Numa máquina
  sem cache, a primeira construção baixa as imagens base e leva mais (pendente — a pessoa mede ao ensaiar).

## Bloco 3 — AC (raiz e intermediária; certificado)

| ONDE | Hospedeiro (script) e dentro do serviço `ac` (`docker compose exec -T ac ...`) |
|---|---|
| QUANDO | pilha no ar (bloco 2); PKI ainda não criada |

```
$ scripts/inicializar_pki.sh
== AC raiz
== AC intermediária, LCRs e cadeia
 ... Certificate is to be certified until Dec  1 12:22:15 2031 GMT (1825 days)
verify OK  /  verify OK
PKI pronta: raiz com serial=<serial da raiz>
== emitindo o certificado do servidor
emitido: servidor mensageiro.lab, serial <serial>, 90 dias, SAN DNS:mensageiro.lab
/proxy/dados/fullchain.pem: OK
fullchain.pem entregue ao proxy (/proxy/dados/fullchain.pem).               rc=0, real 0m6.7s
```
O script chama `criar_raiz.sh` e `criar_intermediaria.sh` no `ac`, e o proxy (que gerou chave cifrada e CSR ao subir)
recebe o `fullchain.pem`. Para mostrar o conteúdo (comandos executados):

```
$ docker compose exec -T ac sh -c 'openssl x509 -in /pki/raiz.pem -noout -text | grep -E "Subject:|Issuer:|Not Before|Not After|Public-Key|ASN1 OID|CA:|Certificate Sign|Signature Algorithm" | sort -u'
   Public-Key: (384 bit) | ASN1 OID: secp384r1 | CA:TRUE | Certificate Sign, CRL Sign
   Not Before: Dec  2 2026 | Not After: Nov 29 2036 (10 anos) | Signature Algorithm: ecdsa-with-SHA384
   Subject = Issuer: C=BR, O=Rede Cerrado Saude, CN=AC Raiz Mensageiro <matrícula do ambiente>
$ docker compose exec -T ac sh -c 'openssl x509 -in /pki/intermediaria.pem -noout -text | grep -E "Subject:|Issuer:|Not After|ASN1 OID|CA:|pathlen|Signature Algorithm" | sort -u'
   ASN1 OID: prime256v1 | CA:TRUE, pathlen:0 | Not After: Dec  1 2031 | Signature Algorithm: ecdsa-with-SHA384
   Subject: CN=AC Intermediaria Mensageiro | Issuer: CN=AC Raiz Mensageiro <matrícula>
$ docker compose exec -T ac ls /pki
acs-confiaveis.pem  crl.pem  intermediaria.pem  raiz.pem
$ docker compose exec -T ac sh -c 'for f in /ac/dados/raiz/*.key /ac/dados/inter/*.key; do echo "$f: $(head -1 $f)"; done'
/ac/dados/raiz/raiz.key: <1ª linha: cabeçalho PEM "BEGIN ENCRYPTED" + tipo PKCS#8, isto é, chave cifrada com senha>
/ac/dados/inter/inter.key: <idem>
$ docker compose exec -T ac sh -c 'grep -c "BEGIN X509 CRL" /pki/crl.pem'
2
```
- A raiz só assina a intermediária e a LCR da raiz (uma vez); `gerar_lcr.sh` renova só a LCR da intermediária.
- **`openssl x509 -text` de um certificado de usuário**: o roteiro põe isto no bloco 3, mas ainda não há usuário
  (ele nasce no bloco 5). Ver D6; o comando executado está no fim do bloco 5.

## Bloco 4 — HTTPS/mTLS (sem certificado, com certificado, versão do TLS)

| ONDE | Dentro do serviço `ac` (tem `openssl`; resolve o alias `mensageiro.lab`). Opcional: `curl` do hospedeiro |
|---|---|
| QUANDO | PKI pronta (bloco 3), proxy com `fullchain.pem` |

Script do ensaio (`b4_ac.sh`), enviado ao `sh` do contêiner pela entrada padrão: `docker compose exec -T ac sh < b4_ac.sh`

```sh
REQ='GET /saude HTTP/1.1\r\nHost: mensageiro.lab\r\nConnection: close\r\n\r\n'
(printf "$REQ"; sleep 2) | openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab -tls1_3 -CAfile /pki/raiz.pem -quiet -ign_eof
printf '' | openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab -CAfile /pki/raiz.pem          # versão e cadeia
printf '' | openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab -tls1_2 -CAfile /pki/raiz.pem # deve recusar
d=$(mktemp -d)
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout $d/u.key -out $d/u.csr -subj "/C=BR/O=Rede Cerrado Saude/CN=alice"
/ac/scripts/emitir.sh usuario alice < $d/u.csr > $d/u.crt
(printf "$REQ"; sleep 2) | openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab -tls1_3 -CAfile /pki/raiz.pem -cert $d/u.crt -key $d/u.key -quiet -ign_eof
rm -rf $d
```
Saídas reais:
```
1) sem certificado:     depth=2 ... AC Raiz / depth=1 ... AC Intermediaria / depth=0 ... mensageiro.lab (verify return:1)
                        HTTP/1.1 400 Bad Request   Server: nginx            (corpo: 400 No required SSL certificate was sent)
2) versão e cadeia:     0 s:CN = mensageiro.lab / 1 s:CN = AC Intermediaria Mensageiro
                        New, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384    Verify return code: 0 (ok)
3) TLS 1.2:             error:0A00042E ... tlsv1 alert protocol version ... SSL alert number 70   New, (NONE), Cipher is (NONE)
4) com certificado:     HTTP/1.1 200 OK   Server: nginx   Content-Type: application/json   (corpo {"status": "ok"})
```
- O certificado do passo 4 é um certificado temporário de "alice" emitido pela AC só para esta prova (descartado
  no `rm -rf`); o registro de verdade é o bloco 5. O `emitir.sh` aceita porque o CSR traz só o DN.
- Variante do hospedeiro (executada): `docker compose cp ac:/pki/raiz.pem <pasta>/raiz.pem` e
  `curl -sS -m 10 --ssl-no-revoke --resolve mensageiro.lab:8443:127.0.0.1 --cacert <pasta>/raiz.pem -i https://mensageiro.lab:8443/saude`
  → `HTTP/1.1 400 Bad Request`, `Server: nginx`. Sem `--ssl-no-revoke` o `curl` do Windows (Schannel) falha antes:
  `schannel: the revocation status is unknown` (ver D4). Com certificado de cliente o `curl` do Windows não foi usado
  (Schannel pede PKCS#12): usar o `s_client` do `ac`.

## Bloco 5 — Registro de Alice e Bruno; arquivo de chaves cifrado

| ONDE | Hospedeiro (script) → executa `docker compose exec` no `cliente` e no `ac` |
|---|---|
| QUANDO | PKI pronta e `proxy` no ar; senha em `MENSAGEIRO_SENHA` (sem ela o programa pede por `getpass`, que não funciona com `-T`) |

```
$ export MENSAGEIRO_SENHA=<senha>
$ scripts/registrar_usuario.sh alice
+ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py registrar alice
registrado: alice
  chaves (cifradas): /dados/alice/chaves.enc
  CSR (só o DN, sem chave privada): /dados/alice/csr.pem
+ docker compose exec -T cliente cat /dados/alice/csr.pem | scripts/emitir_usuario.sh alice | docker compose exec -T cliente python mensageiro.py instalar-certificado alice
emitido: usuario alice, serial <serial>, 365 dias, SAN email:alice@cerradosaude.lab
certificado instalado: alice (serial <serial>, válido até 2027-12-02)
+ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py publicar alice
pacote publicado: alice                                                      rc=0
$ scripts/registrar_usuario.sh bruno      → mesma saída com bruno             rc=0
$ scripts/registrar_usuario.sh eva        → mesma saída com eva (necessária para os ataques, bloco 7)
```
Arquivo de chaves e diretório (comandos executados):
```
$ docker compose exec -T cliente ls -l /dados/alice
-rw-r--r-- certificado.pem (790 B) | -rw------- chaves.enc (393 B) | drwxr-xr-x confianca | csr.pem (408 B) | mensageiro.log
$ docker compose exec -T cliente python -I -c '
d=open("/dados/alice/chaves.enc","rb").read()
print("tamanho:",len(d),"bytes; versao(1o byte):",d[0]); print("primeiros 48 bytes:",d[:48].hex())
for t in (b"PRIVATE",b"p256",b"ed25519",b"x25519",b"alice",b"BEGIN"): print("contem",t,":",t in d)'
tamanho: 393 bytes; versao(1o byte): 1
primeiros 48 bytes: 01af38ed...(hexa ilegível)
contem b'PRIVATE' : False   (idem para b'p256', b'ed25519', b'x25519', b'alice', b'BEGIN': todos False)
$ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py diretorio --como alice
alice
bruno
eva
```
Certificado de usuário (o `openssl x509 -text` que o roteiro pede no bloco 3, executado aqui, depois do registro):
```
$ docker compose exec -T ac sh -c 'openssl x509 -in /ac/dados/inter/emitidos/<SERIAL>.pem -noout -text | grep -E "Issuer:|Subject:|Not Before|Not After|ASN1 OID|CA:|Key Usage|TLS Web|email:|Signature Algorithm" | sort -u'
 Subject: C=BR, O=Rede Cerrado Saude, CN=alice | Issuer: CN=AC Intermediaria Mensageiro
 CA:FALSE | Key Usage: critical | Extended Key Usage: TLS Web Client Authentication | email:alice@cerradosaude.lab
 ASN1 OID: prime256v1 | Not Before 2026-12-02 / Not After 2027-12-02 (365 dias) | Signature Algorithm: ecdsa-with-SHA256
```
`<SERIAL>` é o número impresso na linha `emitido: usuario alice, serial ...` do registro.

## Bloco 6 — Mensagens (Alice→Bruno, envelope no servidor, Bruno lê, Bruno responde)

| ONDE | Hospedeiro → `docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py <comando>` |
|---|---|
| QUANDO | alice, bruno (e eva) registrados (bloco 5); `MENSAGEIRO_SENHA` exportada |

```
$ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py enviar alice bruno "Oi Bruno, reuniao as 15h na sala azul"
primeiro contato com bruno: chaves fixadas (SHA-256 <impressão de 64 hexa>)
mensagem enviada: alice -> bruno (id <32 hexa>)                              rc=0
$ docker compose exec -T cliente ls -R /simulacao/servidor/caixas
/simulacao/servidor/caixas/bruno:   <32 hexa>.json
$ docker compose exec -T cliente sh -c 'cat /simulacao/servidor/caixas/bruno/*.json | cut -c1-400'
{"envelope": {"assinatura": "<Base64>", "cabecalho": {"de": "alice", "efemera_pub": "<Base64>", "id": "<hexa>", "momento": 1796214244, "para": "bruno", "sal": "<Base64>", "versao": 1}, "cifrado": "<Base64 ilegível...
$ docker compose exec -T cliente grep -rlF "reuniao" /simulacao/servidor ; echo "código do grep: $?"
código do grep: 1                       (nenhum arquivo do servidor contém o texto)
$ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py receber bruno
[2026-12-02 12:24:04 UTC] alice: Oi Bruno, reuniao as 15h na sala azul
1 aceita(s), 0 descartada(s)                                                 rc=0
$ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py enviar bruno alice "Combinado, Alice. Levo os relatorios"
mensagem enviada: bruno -> alice (id <32 hexa>)                              rc=0
$ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py receber alice
[2026-12-02 12:24:10 UTC] bruno: Combinado, Alice. Levo os relatorios
1 aceita(s), 0 descartada(s)                                                 rc=0
$ docker compose exec -T -e MENSAGEIRO_SENHA cliente python mensageiro.py historico alice
[2026-12-02 12:24:10 UTC] bruno: Combinado, Alice. Levo os relatorios
```
O cabeçalho aparece em claro no servidor (é o AAD): só o texto é cifrado. Isso é a "limitação de metadados"
(remetente, destinatário, horário e tamanho visíveis).

## Bloco 7 — Ataques (cenários 1 a 9)

| ONDE | Hospedeiro → `docker compose exec` no `cliente`; o comando roda como Eva |
|---|---|
| QUANDO | alice, bruno e eva registrados; Eva com certificado **ainda válido** (a revogação é o bloco 8); `MENSAGEIRO_SENHA`, `MENSAGEIRO_SENHA_ALICE` e `MENSAGEIRO_SENHA_BRUNO` exportadas (a senha de Eva é a `MENSAGEIRO_SENHA`; as das vítimas só os cenários de mensagem usam) |

Forma do comando (um por cenário):
```
$ docker compose exec -T -e MENSAGEIRO_SENHA -e MENSAGEIRO_SENHA_ALICE -e MENSAGEIRO_SENHA_BRUNO cliente python mensageiro.py atacar <cenário>
```
Saídas reais (todas com `rc=0`; resumidas):
```
sem-certificado      [ataque sem-certificado] BLOQUEADO — o proxy recusou a conexão sem certificado de cliente: HTTP 400 do nginx (No required SSL certificate was sent)
ac-falsa             [ataque ac-falsa] BLOQUEADO — o proxy recusou o certificado 'alice' emitido por AC falsa (mesmos nomes da AC real, outra chave): HTTP 400 do nginx (The SSL certificate error)
publicar-como-bruno  [ataque publicar-como-bruno] BLOQUEADO — o servidor recusou (403 id_diferente_do_cn): o CN do certificado é eva, não bruno; o pacote de bruno ficou intacto
ler-servidor         [ataque ler-servidor] BLOQUEADO — Eva leu os 4 arquivos do servidor (envelope Alice→Bruno incluído) e não achou o texto-isca em UTF-8 nem em Base64, nem chave privada ...
adulterar            [ataque adulterar] BLOQUEADO — Bruno recusou as duas adulterações por assinatura inválida (1 bit do cifrado; sal do cabeçalho trocado) ...
redirecionar         [ataque redirecionar] BLOQUEADO — destinatário não confere (envelope intacto na caixa de eva: verificação 1); com para=eva no cabeçalho, o cliente de Eva recusa por assinatura inválida (verificação 3) ...
repetir              [ataque repetir] BLOQUEADO — Bruno aceitou a original e recusou a cópia recolocada por Eva como repetida: o id do cabeçalho (assinado) já estava no estado cifrado de Bruno
falsificar           [ataque falsificar] BLOQUEADO — o servidor recusou o POST (403 remetente_diferente_do_cn) e, colocado direto no volume, Bruno recusou por assinatura inválida ...
trocar-chave         [ataque trocar-chave] BLOQUEADO — o cliente de Alice alertou chave alterada e interrompeu o envio (sem --aceitar-chave-nova) ...; pacote original restaurado
```
Cenário desconhecido (executado): `... atacar cenario-inexistente` → `cenário desconhecido: 'cenario-inexistente'. Cenários válidos:` e a
lista numerada de 1 a 10 (`sem-certificado` ... `trocar-chave`, `revogado`), `rc=2`.

## Bloco 8 — Revogação (Eva) e nova tentativa

| ONDE | Hospedeiro (`scripts/revogar.sh`) e `cliente` (`atacar revogado`) |
|---|---|
| QUANDO | depois do bloco 7; Eva ainda válida |

```
$ scripts/revogar.sh --usuario eva
+ docker compose exec -T ac /ac/scripts/revogar.sh --usuario eva
revogado: serial <serial de eva> (keyCompromise).
crl.pem atualizado (LCR da raiz + LCR da intermediária).
+ docker compose exec -T proxy nginx -s reload
proxy recarregado com a nova LCR.                                            rc=0
$ docker compose exec -T -e MENSAGEIRO_SENHA -e MENSAGEIRO_SENHA_ALICE -e MENSAGEIRO_SENHA_BRUNO cliente python mensageiro.py atacar revogado
[ataque revogado] BLOQUEADO — o proxy recusou o certificado revogado de eva pela LCR: HTTP 400 do nginx (The SSL certificate error); serial <serial> consta da LCR      rc=0
```
Para mostrar o serial na LCR da intermediária (executado):
```
$ docker compose exec -T ac sh -c "awk '/BEGIN X509 CRL/{n++} n==2' /pki/crl.pem | openssl crl -noout -text | grep -E 'Issuer|Serial Number|Key Compromise|Next Update'"
 Issuer: ... CN=AC Intermediaria Mensageiro | Next Update: Jan  1 2027 | Serial Number: <serial de eva> | Key Compromise
```
Com `openssl crl -in /pki/crl.pem ...` direto só aparece a **primeira** LCR do arquivo (a da raiz, vazia): ver D5.

## Bloco 9 — Testes (`testar.sh` completo)

| ONDE | Hospedeiro, Git Bash, raiz do clone |
|---|---|
| QUANDO | pilha no ar. **Atenção:** a execução completa recria a AC do zero (`inicializar_pki.sh --recriar`) e registra de novo alice, bruno e eva: o estado dos blocos 5 a 8 é apagado. Por isso o bloco 9 fica depois deles |

```
$ ./testar.sh
== Preparação ==  OK AC_015_1_recria_a_ac_do_zero_no_inicio
== Ambiente ==, == PKI ==, == Transporte ==, == Servidor direto ==, == Registro ==, == Mensagens ==, == Fluxo completo ==, == Ataques ==
(cada teste imprime  OK  <nome>  ou  FALHOU  <nome>)
93/93 testes aprovados                                                       saída 0, duração 464 s (7 min 44 s)
```
Nenhum `FALHOU`. O grupo "Ataques" roda os 10 cenários na ordem do TDD §8, revoga a Eva antes do último e termina
com `AC_015_4_script_executa_os_10_cenarios_da_etapa_7_na_ordem`. O vídeo pode ser editado para tirar a espera
(~8 min), mas o comando é executado inteiro. Contagem: 93 testes nesta versão (`N/N`, N muda com o código).

## Bloco 10 — Código (`montar_envelope` e `abrir_envelope`)

| ONDE | Hospedeiro, num editor ou `sed`/`grep -n` |
|---|---|
| QUANDO | qualquer momento (só leitura) |

```
$ grep -n "^def montar_envelope\|^def abrir_envelope\|^def derivar_chave_mensagem\|^def info_hkdf\|^def verificar_assinaturas_pacote" cliente/cripto.py
312:def verificar_assinaturas_pacote   358:def info_hkdf   362:def derivar_chave_mensagem   367:def montar_envelope   475:def abrir_envelope
$ wc -l cliente/cripto.py
539 cliente/cripto.py
$ sed -n 358,430p cliente/cripto.py     # info_hkdf, derivar_chave_mensagem, montar_envelope
$ sed -n 475,539p cliente/cripto.py     # abrir_envelope
```
Pontos que o código mostra (para a narração): `montar_envelope` — efêmera X25519 nova a cada envio, `os.urandom(16)` de sal,
HKDF-SHA256 com `info = mensageiro-v1|<de>|<para>`, nonce de 12 B, AES-256-GCM com o **cabeçalho canônico como AAD**,
Ed25519 sobre `cabeçalho ‖ nonce ‖ cifrado`, chave derivada zerada no `finally`. `abrir_envelope` — verificações 0 a 6 em ordem
(forma, destinatário, pacote do remetente e chave fixada, **assinatura antes de decifrar**, janela de tempo, repetição,
decifragem), estado só muda depois das seis.

## Erros, divergências e contornos

- **D1 — PDF não lido.** A ferramenta de leitura de PDF não funcionou aqui (`pdftoppm` ausente). Os 10 blocos vêm da
  tabela de `docs/visao-geral.md` §2.4 (que reproduz o PDF §15) e do TDD §6.2. Conferir contra o PDF antes de gravar.
- **D2 — 8443 ocupada.** Havia uma pilha antiga na 8443 (minha, da T-002, criada na pasta principal). Sem derrubá-la, a
  subida da pilha oficial falharia na publicação da porta. Contorno: `docker compose -p <projeto-antigo> down -v` e conferir
  `docker ps` e a rede `mensageiro` antes de gravar.
- **D3 — Git Bash troca caminhos.** Sem `export MSYS_NO_PATHCONV=1`, argumentos como `/dados/alice` viram
  `C:/Program Files/Git/dados/alice` dentro do `docker compose exec` (visto na T-003, com `df -h /dev/shm`). Os scripts do projeto já
  exportam essa variável; nos comandos digitados à mão no vídeo, exportá-la antes. No PowerShell não é necessário, mas
  `./testar.sh` e `scripts/*.sh` precisam de Git Bash (ou WSL).
- **D4 — `curl` do Windows (Schannel).** Falha com `schannel: the revocation status is unknown` por causa da raiz privada;
  contorno: `--ssl-no-revoke`. Certificado de cliente no Schannel exige PKCS#12. Recomendação: usar o `openssl s_client`
  dentro do `ac` (bloco 4).
- **D5 — `openssl crl` lê só a primeira LCR.** O `crl.pem` tem duas (raiz e intermediária); a revogação da Eva está na segunda.
  Contorno: separar com `awk '/BEGIN X509 CRL/{n++} n==2'` (bloco 8).
- **D6 — ordem dos blocos 3, 4 e 5.** O roteiro pede, no bloco 3, o `x509 -text` de um certificado de usuário e, no bloco 4,
  "com certificado (aceito)", mas o usuário só existe depois do bloco 5. Contornos executados: no bloco 4, um certificado
  temporário de "alice" emitido pela AC dentro do `ac`; o `x509 -text` do certificado real fica no fim do bloco 5. A pessoa
  decide se grava nessa ordem ou mostra o certificado do usuário logo depois do registro.
- **D7 — Eva precisa estar registrada antes do bloco 7.** O roteiro não cita o registro da Eva; sem ele os ataques falham
  (a `atacar` roda como Eva). Foi executado ao fim do bloco 5.
- **D8 — variáveis do `atacar`.** Os cenários de mensagem usam as senhas das vítimas em `MENSAGEIRO_SENHA_ALICE` e
  `MENSAGEIRO_SENHA_BRUNO`, além da `MENSAGEIRO_SENHA` (Eva). Sem elas, os cenários 4 a 9 não montam a fixture.
- **D9 — `testar.sh` apaga o estado.** Ele recria a AC e registra os usuários de novo. Rodar só no fim (bloco 9); depois dele os
  blocos 5 a 8 não podem ser repetidos sem recriar o ambiente.
- **D10 — senha única só no ensaio.** Para simplificar, alice, bruno e eva usaram a mesma senha (uma variável). No vídeo, o
  `getpass` interativo não funciona com `-T`: usar a variável de ambiente. A senha aparece na tela se digitada; preferir
  variável definida antes de gravar.
- **Não medido / pendente — a pessoa confere:** tempo do `docker compose up -d --build` sem cache de imagens; execução no
  PowerShell dos comandos `docker compose ...` (os scripts `.sh` exigem Git Bash/WSL); gravação propriamente dita.
