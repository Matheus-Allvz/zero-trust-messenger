# TDD — Mensageiro Seguro com Docker

> Documenta o COMO (arquitetura, contratos, fluxos). Sem código de implementação: nomes de funções, rotas e arquivos aparecem só como contrato ou estrutura pedida pelo cartão C-005. Hipóteses: `[PREMISSA]`; lacunas: `[PRECISA CLAREZA]`.

| Campo | Valor |
|---|---|
| Feature | `001-mensageiro-seguro` |
| Autor | Saturno (arquiteto) |
| Data | 2026-12-01 |
| Status | Em revisão |
| Satisfaz (PRD) | REQ-001 a REQ-018 |
| Decisões (upstream) | ADR-001 a ADR-015; RFC-001 e RFC-002 |

Siglas já definidas no PRD e nos RFCs (AC, LCR, CSR, SAN, mTLS, E2EE, AAD, HKDF, TOFU) mantêm o mesmo sentido. Novas: **CN** = nome comum do certificado; **DN** = nome completo do titular; **tmpfs** = disco em memória; **EKU** = uso estendido da chave.

## 1. Contexto

Não há código do projeto. O enunciado (PDF) e o PRD fixam o quê; os ADRs fixam as escolhas. Do `trabalho.zip` reaproveita-se (visão-geral §3.1): `raiz.cnf` e `intermediaria.cnf` (perfis de extensão), `preparar_ac`, e a estrutura dos scripts t3/t4/t5/t7/t8 e do `lab.conf` do nginx, com ajustes listados em §4.3 e §4.4. Não se reaproveita nada de `saida/` (chaves), do Identity-Service nem o código do Cofre-AES (só o padrão "KDF + AES-GCM com AAD", reescrito com `cryptography`).

## 2. Problema

Entregar um ambiente de 4 serviços em que: (a) só quem tem certificado da ICP própria chega ao servidor; (b) o servidor, não confiável, só guarda dados públicos ou envelopes cifrados e assinados; (c) 10 ataques da Eva terminam em `BLOQUEADO`; (d) um único script de testes comprova tudo em clone limpo. Verificável pelas 137 ACs do PRD (P0: 133, P1: 4).

## 3. Escopo

**In:** os REQ-001 a REQ-018 do PRD: compose, AC, proxy, servidor, cliente (CLI e criptografia), ataques, testes, e o que o README e o vídeo precisam mostrar (roteiro de blocos mapeado em §6.2).

**Out (casa com o PRD §6):** extensões da §18 do PDF (grupos, OCSP, ratchet, interface web, anexos); esconder metadados; produção real (alta disponibilidade, nuvem); mensagens em grupo, vários dispositivos e recuperação de senha; rotação da chave do Identity-Service (D8); conferência visual das tabelas do PDF (D1, com a pessoa).

## 4. Solução técnica

### 4.1 Arquitetura

```mermaid
flowchart LR
  H[Hospedeiro: scripts/, testar.sh, docker compose] -- exec -T --> AC
  H -- exec --> CL
  subgraph rede mensageiro
    AC[ac: OpenSSL, sem porta]
    PX[proxy: nginx 8443, alias mensageiro.lab]
    SV[servidor: Flask+gunicorn, expose 8000]
    CL[cliente: CLI Python, sleep infinity]
  end
  CL -- HTTPS TLS1.3 mTLS --> PX
  PX -- HTTP + X-Proxy-Token + X-Cliente-* --> SV
  AC -. escreve .-> V1[(pki_publico)]
  V1 -. ro .-> PX
  V1 -. ro .-> SV
  H -- publica só 8443 --> PX
```

| Componente | Responsabilidade | Não faz |
|---|---|---|
| `ac` | Cria raiz e intermediária; emite certificados a partir de CSR; recusa CSR inválido; revoga por número de série; gera LCR | Não tem porta de rede; não conhece chaves de usuário nem participa de mensagens |
| `proxy` (nginx) | TLS 1.3, mTLS, LCR; repassa identidade ao servidor com token; gera a própria chave cifrada e o CSR do servidor | Não interpreta mensagens |
| `servidor` | Checa token e `SUCCESS`; autoriza pelo CN; guarda diretório de pacotes e caixas; serve a LCR | Sem chave que decifre ou assine; sem criptografia (valida só estrutura) |
| `cliente` | Gera chaves, cifra e assina, valida pacotes e LCR, recebe com 6 verificações, simula os ataques | Não confia no servidor para nada de conteúdo |
| Hospedeiro | `scripts/` encadeiam `docker compose exec -T` (ADR-005); `testar.sh` | — |

### 4.2 Estrutura de pastas e compose (ADR-015, ADR-014)

| Caminho | Conteúdo |
|---|---|
| `docker-compose.yml`, `.env.exemplo`, `.gitignore`, `.gitattributes` (`eol=lf`), `.dockerignore`, `README.md`, `testar.sh` | raiz |
| `ac/` | `Dockerfile` (debian slim + openssl + bash, sem Python), `openssl/{raiz.cnf,intermediaria.cnf}`, `scripts/{_comum.sh,criar_raiz.sh,criar_intermediaria.sh,emitir.sh,revogar.sh,gerar_lcr.sh}` |
| `proxy/` | `Dockerfile` (nginx fixado + openssl) , `nginx.conf.modelo`, `entrypoint.sh` |
| `servidor/` | `Dockerfile` (python:3.12-slim), `app.py`, `requirements.txt` |
| `cliente/` | `Dockerfile` (python:3.12-slim), `requirements.txt`, `cripto.py`, `pki.py`, `rede.py`, `mensageiro.py`, `ataques.py`, `tests/` |
| `scripts/` (hospedeiro) | `gerar_env.sh`, `inicializar_pki.sh`, `emitir_servidor.sh`, `emitir_usuario.sh`, `registrar_usuario.sh`, `revogar.sh`, `gerar_lcr.sh` |

**Compose (REQ-001):** rede única `mensageiro`; os 4 serviços nela; `proxy` com alias `mensageiro.lab` e **única** publicação `8443:8443`; `servidor` só com `expose: 8000` (AC-001.3/4/7); `cliente` com `sleep infinity` (AC-001.8); imagens Python de `python:3.12-slim` com `requirements.txt` fixado (AC-018.5) `[PREMISSA: versões exatas de cryptography, requests, flask e gunicorn são fixadas na implementação; a visão-geral cita cryptography 50.0.1 só como referência do Cofre-AES]`.

| Volume | Montagem |
|---|---|
| `ac_dados` | `ac`: chaves cifradas, `index.txt`, serial, crlnumber, certificados emitidos |
| `pki_publico` | `ac` rw; `proxy` e `servidor` ro: `raiz.pem`, `intermediaria.pem`, `acs-confiaveis.pem`, `crl.pem` |
| `proxy_dados` | `proxy`: `servidor.key` (cifrada), `servidor.csr`, `fullchain.pem` |
| `servidor_dados` | `servidor` rw; `cliente` em `/simulacao/servidor` rw só para `atacar` (ADR-015) |
| `dados_alice`, `dados_bruno`, `dados_eva` | `cliente` em `/dados/<id>` |

**`.env` (fora do Git, gerado por `gerar_env.sh` com `openssl rand`):** matrícula, senhas da raiz e da intermediária, senha da chave do servidor, `PROXY_TOKEN`, senhas de teste dos usuários. Entrega por serviço: `ac` (matrícula, senhas da AC); `proxy` (senha da chave do servidor, token); `servidor` (token); `cliente` **nenhuma** (senhas de usuário entram por `exec -e`). A matrícula vem do ambiente; sem ela o script usa `000000` e avisa `[PREMISSA]` (ver §10). `.env.exemplo` não tem valores.

Nenhum Dockerfile faz `COPY` de chave ou `.env` (AC-018.3).

### 4.3 Scripts da AC (ADR-001, ADR-005, ADR-006)

Executam no contêiner `ac`; senhas por `-passin/-passout env:`; chaves privadas `-aes256`.

| Script | Faz | Reaproveita do zip | Muda |
|---|---|---|---|
| `_comum.sh` | `preparar_ac` (index, serial aleatório de 8 B, crlnumber); constantes (O, matrícula) | `_comum.sh` quase integral | lê variáveis do ambiente, não de `aluno.env` |
| `criar_raiz.sh` | Chave P-384 cifrada; autoassinado SHA-384, 3650 dias; CN `AC Raiz Mensageiro <matrícula>` | `t3_ac_raiz.sh` | `-aes256`; CN novo |
| `criar_intermediaria.sh` | Chave P-256 cifrada; CSR; emitida pela raiz (`CA:TRUE`, `pathlen:0`, 1825 d); gera a LCR da raiz **uma vez** (3650 d) e a primeira LCR da intermediária; monta `crl.pem`, `raiz.pem`, `intermediaria.pem`, `acs-confiaveis.pem` | `t4_ac_intermediaria.sh` | senha; LCR da raiz aqui (AC-002.6); verifica a cadeia |
| `emitir.sh <servidor\|usuario> <id> [email]` | Lê o CSR do stdin; imprime o certificado PEM no stdout; guarda cópia por número de série | `t5` e `t7` (parte `openssl ca`) | recusas abaixo |
| `revogar.sh <serial> \| --usuario <id>` | Normaliza o serial (maiúsculas), confere no `index.txt` e marca revogado (`keyCompromise`); `--usuario` resolve o serial pelo CN | `t8` | por serial (AC-004.4) |
| `gerar_lcr.sh` | Gera só a LCR da intermediária (30 d) e remonta `crl.pem` (raiz + intermediária) de forma atômica | `t8` | não toca a chave da raiz |

**LCR da raiz gerada uma única vez:** a raiz só assina a intermediária e a LCR da raiz (vazia, 3650 dias) no mesmo ato, para nenhum script rotineiro usar a chave da raiz depois (AC-002.6). Isso deve constar no README e ser dito no bloco 3 do vídeo; `gerar_lcr.sh` renova apenas a LCR da intermediária.

**Recusas de `emitir.sh` (AC-004.1/2), nesta ordem:** (1) CSR legível; (2) assinatura do CSR válida (`openssl req -verify`); (3) chave pública EC P-256; (4) CN do CSR igual ao `id` do argumento e dentro do regex do ADR-009; (5) CSR sem `basicConstraints CA:TRUE` nem outras extensões (inspeção do texto do CSR). Extensões, SAN (`DNS:mensageiro.lab` ou `email:<id>@cerradosaude.lab`), EKU, validade (90 d servidor, 365 d usuário) vêm do perfil e dos argumentos, nunca do CSR (`copy_extensions = none`). Perfis: servidor `serverAuth`; usuário `clientAuth`; ambos `CA:FALSE` crítico e `keyUsage digitalSignature`. Saída de erro com código ≠ 0 e mensagem explícita.

**Fluxo do certificado de usuário (ADR-005):** `registrar_usuario.sh <id>` encadeia: `mensageiro.py registrar <id>` (gera as três chaves, grava o arquivo cifrado e o CSR) → `emitir_usuario.sh` (CSR do cliente por pipe para `emitir.sh`) → `mensageiro.py instalar-certificado <id>` (lê o PEM do stdin; confere que a chave pública do certificado é a do CSR local e que a cadeia fecha; grava `certificado.pem` e a confiança) → `mensageiro.py publicar <id>`. Cada passo imprime o comando executado, para aparecer no vídeo. A senha é pedida uma vez e propagada no script por `MENSAGEIRO_SENHA`.

**Servidor:** o `proxy` gera, na primeira partida, chave P-256 cifrada e o CSR; `emitir_servidor.sh` leva o CSR à AC e devolve `fullchain.pem` (servidor + intermediária). O `proxy` espera `fullchain.pem`, `crl.pem` e as variáveis de segredo antes de iniciar o nginx; enquanto isso o contêiner fica de pé (AC-001.1).

### 4.4 nginx (REQ-005, REQ-006; ADR-003, ADR-004, ADR-006, ADR-008)

Modelo reaproveitado de `lab.conf` com as mudanças abaixo; o `entrypoint.sh` substitui o token e grava a configuração final **na tmpfs** (o token não fica na imagem nem no volume).

| Diretiva | Valor | Origem |
|---|---|---|
| `listen` | `8443 ssl` | trocado |
| `ssl_certificate` / `ssl_certificate_key` | `fullchain.pem` / `servidor.key` (cifrada) | `lab.conf` |
| `ssl_password_file` | arquivo na tmpfs, escrito do `.env` na partida | novo (D3) |
| `ssl_protocols` | `TLSv1.3` somente | era `TLSv1.2 TLSv1.3` |
| `ssl_verify_client` | `on` (não `optional`) | era `optional` |
| `ssl_client_certificate` | `acs-confiaveis.pem` (raiz + intermediária) | `lab.conf` |
| `ssl_verify_depth` | `2` | `lab.conf` |
| `ssl_crl` | `crl.pem` (LCR da raiz e da intermediária; o nginx exige as duas para a cadeia de 3 níveis) | `lab.conf` |
| `client_max_body_size` | 128k | novo |
| `map` do CN | extrai `CN=` de `$ssl_client_s_dn` para `$cliente_cn` | novo |
| `location /` | repasse HTTP 1.1 a `http://servidor:8000` | era `return` |
| cabeçalhos ao servidor | `X-Proxy-Token`, `X-Cliente-Verify` (`$ssl_client_verify`), `X-Cliente-DN`, `X-Cliente-Serial`, `X-Cliente-CN`; todos definidos pelo nginx, o que substitui qualquer cabeçalho homônimo do cliente | novo (AC-006.1) |

Recarga após revogar: `nginx -s reload`, feita por `scripts/revogar.sh` (ADR-006). **Redação do AC-005.5:** o PRD diz "recusá-la (HTTP 400)"; pelo ADR-008, **HTTP 400 do nginx ou alerta/queda TLS contam como recusa**. A Vênus aplica a mudança no PRD (AC-005.5 e referências em AC-013.1, 013.2 e 013.4); o design e os testes já seguem o ADR-008.

`[PREMISSA]` Com `ssl_verify_client on`, certificado ausente, de outra AC ou revogado dá HTTP 400 do nginx (ou alerta TLS); confirmar na implementação.

### 4.5 API do servidor (REQ-006, 008, 010; ADR-002, ADR-003)

Todas as rotas passam por três portões, nesta ordem, antes de qualquer lógica: (1) `X-Proxy-Token` igual ao segredo (comparação em tempo constante), senão **403** `proxy_nao_autenticado`; (2) `X-Cliente-Verify` presente e igual a `SUCCESS`, senão **403** `cliente_nao_verificado` (AC-006.2/3); (3) `X-Cliente-CN` no regex de ids e igual ao CN de `X-Cliente-DN`, senão **403** `identidade_invalida`. A identidade do chamador é o CN. Erros: JSON `{"erro":"<codigo>","detalhe":"<texto>"}`.

| Rota | Entrada | Regras | Saída |
|---|---|---|---|
| `GET /saude` | — | só portões | 200 `{"status":"ok"}` |
| `PUT /pacotes/<id>` | pacote (§5.2), ≤ 16 KiB | `<id>` válido; `<id>` = CN (senão 403 `id_diferente_do_cn`, AC-008.5); `corpo.id` = `<id>` (senão 422); estrutura exata dos campos; substitui o anterior do mesmo dono | 200 `{"id":...}` |
| `GET /pacotes` | — | — | 200 `{"usuarios":["alice","bruno"]}` (AC-008.6) |
| `GET /pacotes/<id>` | — | — | 200 pacote; 404 `nao_encontrado` |
| `POST /mensagens` | envelope (§5.3), ≤ 64 KiB | estrutura exata; `cabecalho.de` = CN (senão 403 `remetente_diferente_do_cn`, AC-010.9); `para` com pacote publicado (senão 422 `destinatario_desconhecido`); `id` hex de 32 caracteres e inédito na caixa (senão 409 `id_repetido`); nome do arquivo gerado pelo servidor | 201 `{"id":...,"armazenamento_id":...}` (AC-010.10) |
| `GET /mensagens` | — | só a caixa do CN, da mais antiga à mais nova | 200 `{"mensagens":[{"armazenamento_id":"<hex 32>","envelope":{...}},...]}` |
| `DELETE /mensagens/<armazenamento_id>` | `<armazenamento_id>` = nome gerado pelo servidor ao gravar (o mesmo devolvido em `GET /mensagens`), **não** o id do cabeçalho; regex hex de 32 caracteres | só o dono da caixa; remove o arquivo mesmo que o envelope no volume tenha `id` adulterado ou ilegível | 204; 404 |
| `GET /lcr` | — | lê `crl.pem` de `pki_publico` | 200 PEM; 503 `lcr_indisponivel` |

Persistência: um arquivo JSON por pacote e por envelope (`{"recebido_em":...,"envelope":{...}}`) no volume; gravação atômica (temporário + substituição) sob trava; 1 processo com várias threads. O servidor nunca decifra, nunca valida assinatura e nunca guarda chave privada (AC-018.6).

### 4.6 Cliente: comandos de `mensageiro.py`

Senha: variável `MENSAGEIRO_SENHA`; se ausente, `getpass`. Diretório do usuário no cliente: `chaves.enc`, `estado.enc`, `csr.pem`, `certificado.pem`, `confianca/{raiz.pem,intermediaria.pem}`, `mensageiro.log` (log técnico, sem texto de mensagem nem chave).

| Comando | Comportamento | ACs principais |
|---|---|---|
| `registrar <id>` | Gera P-256, Ed25519 e X25519; grava as três privadas num único `chaves.enc`; grava `csr.pem` (CN = id, e-mail no SAN do perfil da AC). Não toca a rede | 007.1/2/7/8/9, 003.8 |
| `instalar-certificado <id>` | Ver §4.3 | 003.8, 005.9 |
| `publicar <id>` | Monta o pacote (§5.2), assina duas vezes e envia com `PUT /pacotes/<id>` | 008.1-4 |
| `diretorio [--como <id>]` | `GET /pacotes` e imprime. A consulta exige certificado mTLS, então é feita com o certificado e a senha de `<id>`; sem `--como` só funciona se houver um único usuário com certificado instalado (T-014) | 008.6 |
| `enviar <de> <para> <texto>` | Fluxo §7.1; opção `--aceitar-chave-nova` | 009, 010 |
| `receber <usuario>` | Fluxo §7.2 | 011, 012 |
| `historico <usuario>` | Mostra mensagens guardadas em `estado.enc` | 012.4 |
| `atacar <cenario>` | Ver §8. Cenário desconhecido: lista os 10 válidos, código 2 | 013, 014 |

### 4.7 Dados e criptografia do cliente

Convenções (ADR-011): JSON canônico = chaves ordenadas, separadores `,` e `:` sem espaços, ASCII com escapes, UTF-8, só strings e inteiros; Base64 padrão estrito; o receptor valida estrutura e tipos, rejeita chaves repetidas, extras ou ausentes, e **re-serializa** para obter os bytes de AAD e de assinatura.

#### Funções de `cripto.py` e `pki.py` (contratos)

| Função | Entrada → saída | Observações |
|---|---|---|
| `canonizar(obj)` | objeto → bytes | única fonte de AAD e de bytes assinados |
| `b64e`, `b64d` | bytes ↔ texto | `b64d` valida e recodifica para comparar |
| `gerar_chaves()` | → P-256, Ed25519, X25519 | `cryptography` |
| `cifrar_arquivo_chaves(id, senha, chaves)` | → bytes | formato §5.1 |
| `abrir_arquivo_chaves(id, senha, bytes)` | → chaves | falha única `ErroAbertura` com mensagem genérica (AC-007.8) |
| `cifrar_estado`, `abrir_estado` | idem, AAD de estado | §5.5 |
| `montar_pacote(id, chaves, cert_pem, agora)` | → pacote | §5.2; duas assinaturas |
| `impressao(pacote)` | → SHA-256 hex de `ed25519_pub ‖ x25519_pub` | fixação |
| `montar_envelope(de, para, texto, chaves_de, pacote_para, agora)` | → envelope | §7.1, passos 3-9 |
| `abrir_envelope(env, usuario, chaves, estado, resolver_pacote, agora)` | → texto ou `MensagemDescartada(codigo, motivo, detalhe)` | §7.2; chave derivada em `bytearray` zerado ao fim (AC-012.3) `[PREMISSA: o Python não garante apagar todas as cópias; melhor esforço declarado no README]` |
| `validar_cadeia(cert_pem, raiz, inter, agora)` | → ok ou erro com causa | verificação explícita: folha→intermediária→raiz com `verify_directly_issued_by`, validade, `basicConstraints`/`pathlen`, EKU `clientAuth`, CN = id; ADR-007 |
| `validar_lcr(lcr_pem, raiz, inter, agora)` | → LCRs verificadas | assinatura pela raiz/intermediária, `nextUpdate` não vencido; vencida = erro (ADR-006) |
| `revogado(cert, lcrs)` | → bool | por número de série e emissor |
| `validar_pacote(pacote, id_esperado, ...)` | → ok ou erro | ordem em §7.1 passo 1 |
| `criar_csr(chave_p256, id)` | → CSR PEM | DN `C=BR, O=Rede Cerrado Saude, CN=<id>` |
| `exportar_p256_cifrada(chave, senha)` | → PKCS#8 cifrado | só para a tmpfs (ADR-007) |

`rede.py` monta a sessão HTTPS: confia só em `confianca/raiz.pem`, TLS ≥ 1.3, apresenta o certificado do usuário com a chave exportada cifrada em `/dev/shm`, apagada em `finally` (AC-005.9, AC-007.9); expõe uma função por rota da API.

## 5. Formatos exatos

### 5.1 Arquivo de chaves (`chaves.enc`)
Binário: `versão (1 B = 1) ‖ sal (16 B aleatórios) ‖ nonce (12 B) ‖ texto cifrado + etiqueta GCM`. Chave: scrypt n=2^15, r=8, p=1 sobre a senha, 32 B. AES-256-GCM, **AAD = id do usuário** (bytes UTF-8). Conteúdo claro (JSON canônico): `{"p256":"<b64 PKCS#8 DER>","ed25519":"<b64>","x25519":"<b64>"}`. Sem trecho legível (AC-007.7). Senha errada, arquivo ausente, arquivo corrompido ou id diferente produzem a mesma mensagem: "Não foi possível abrir as chaves."

### 5.2 Pacote público
```
{ "corpo": { "tipo":"pacote-publico", "versao":1, "id":"alice",
             "ed25519_pub":"<b64 32 B>", "x25519_pub":"<b64 32 B>",
             "certificado_pem":"<PEM>", "publicado_em":"AAAA-MM-DDTHH:MM:SSZ" },
  "assinatura_ed25519":"<b64 64 B>", "assinatura_p256":"<b64 DER>" }
```
Bytes assinados: `canonizar(corpo)`. Ed25519 com a chave do corpo; ECDSA-SHA256 com a chave do certificado. O validador exige as duas, mais cadeia, validade, LCR, EKU, CN = `corpo.id` (vínculo, AC-008.3, AC-009.5).

### 5.3 Envelope
```
{ "cabecalho": { "versao":1, "de":"alice", "para":"bruno", "id":"<hex 32>",
                 "momento":<segundos Unix UTC>, "efemera_pub":"<b64 32 B>", "sal":"<b64 16 B>" },
  "nonce":"<b64 12 B>", "cifrado":"<b64 texto cifrado + etiqueta>", "assinatura":"<b64 64 B>" }
```
`cab = canonizar(cabecalho)`. AES-256-GCM com chave de 32 B, nonce de 12 B e AAD = `cab`. Assinatura Ed25519 sobre `cab ‖ nonce ‖ cifrado` (bytes crus). Chave da mensagem: X25519(efêmera privada, X25519 pública do destinatário) → HKDF-SHA256, sal = `sal`, `info` = `mensageiro-v1|<de>|<para>`, 32 B. Texto: UTF-8, ≤ 8 KiB. Dois envios do mesmo texto diferem em id, efêmera, sal, nonce, cifrado e assinatura (AC-010.8).

### 5.4 LCR
`crl.pem` = LCR da raiz seguida da LCR da intermediária (AC-004.5). O cliente a baixa em `GET /lcr`, separa as duas e valida cada uma.

### 5.5 Estado local (`estado.enc`)
Mesmo contêiner binário de §5.1 (sal próprio) com **AAD = `mensageiro-v1|estado|<id>`**. Conteúdo: `{"ids_recebidos":[hex...],"fixados":{"bruno":"<hex SHA-256>"},"historico":[{"id","de","momento","texto"}]}`. Escrita atômica; o id só entra depois das 6 verificações.

## 6. Rastreabilidade

### 6.1 Mapa REQ → componente (consumido por spec e eval)

| REQ | ACs | Prio. | Componentes / contratos | Tag de teste |
|---|---|---|---|---|
| REQ-001 | 001.1-9 | P0 | Compose (§4.2), imagens, volumes | [e2e] |
| REQ-002 | 002.1-7 | P0 | `criar_raiz.sh`, `criar_intermediaria.sh`, `*.cnf`, ADR-001 | [e2e] |
| REQ-003 | 003.1-10 | P0 | `emitir.sh`, perfis, `emitir_*.sh`, `registrar_usuario.sh`, `criar_csr` | [e2e] |
| REQ-004 | 004.1-5 | P0 | `emitir.sh` (recusas), `revogar.sh`, `gerar_lcr.sh`, `index.txt` | [e2e] |
| REQ-005 | 005.1-9 | P0 | nginx (§4.4), `rede.py`, ADR-006/008 | [e2e] |
| REQ-006 | 006.1-3 | P0 | nginx (cabeçalhos), portões da API (§4.5), ADR-003 | [e2e] |
| REQ-007 | 007.1-9 | P0 | `registrar`, `cifrar/abrir_arquivo_chaves`, §5.1 | [unit][e2e] |
| REQ-008 | 008.1-6 | P0 | `montar_pacote`, `PUT/GET /pacotes`, §5.2, ADR-010 | [unit][e2e] |
| REQ-009 | 009.1-7 | P0 | `validar_pacote/cadeia/lcr`, TOFU em `enviar`, `estado.enc` | [unit][e2e] |
| REQ-010 | 010.1-10 | P0 | `montar_envelope`, §5.3, `POST /mensagens` | [unit][e2e] |
| REQ-011 | 011.1-11 | P0 | `abrir_envelope`, `receber` (§7.2) | [unit][e2e] |
| REQ-012 | 012.1-4 | P1 | `MensagemDescartada`, log, `bytearray` zerado, `estado.enc` | [unit][e2e] |
| REQ-013 | 013.1-4 | P0 | `ataques.py` cenários 1, 2, 3, 10 | [e2e] |
| REQ-014 | 014.1-7 | P0 | `ataques.py` cenários 4-9 e lista | [e2e] |
| REQ-015 | 015.1-8 | P0 | `testar.sh`, `inicializar_pki.sh --recriar`, `tests/` | [e2e][unit] |
| REQ-016 | 016.1-14 | P0 | roteiro de vídeo (§6.2); nada de código | [manual] |
| REQ-017 | 017.1-7 | P0 | `README.md` | [manual] |
| REQ-018 | 018.1-7 | P0 | `.gitignore`, Dockerfiles, `requirements.txt`, volumes, portões | [unit][e2e][manual] |

### 6.2 Itens do cartão → bloco do vídeo

| Item | Bloco | REQ |
|---|---|---|
| Compose e arquitetura | 1 (mostrar `docker-compose.yml`) e 2 (subida + listagem) | 001 |
| Scripts da AC e certificado | 3 (`criar_raiz`, `criar_intermediaria`, `openssl x509 -text` de um usuário) | 002, 003 |
| nginx e mTLS | 4 (sem certificado recusado, com certificado aceito, versão do TLS) | 005, 006 |
| `registrar`, arquivo cifrado, pacote | 5 | 007, 008 |
| `enviar`, `receber`, envelope no servidor | 6 | 009-012 |
| 10 cenários | 7 (comentar o mecanismo de cada) | 013, 014 |
| `revogar.sh` + `atacar revogado` | 8 | 004, 005, 013 |
| `testar.sh` | 9 | 015 |
| `cripto.py` | 10 (`montar_envelope` e `abrir_envelope`, comentadas) | 010, 011 |

## 7. Fluxos

### 7.1 Envio (Etapa 5, REQ-009/010)

```mermaid
sequenceDiagram
  participant A as cliente alice
  participant P as proxy
  participant S as servidor
  A->>P: GET /pacotes/bruno e GET /lcr (mTLS)
  P->>S: + token e X-Cliente-*
  A->>A: 0 forma; 1 TOFU; 2 cadeia, validade, LCR; 3 assinaturas e vínculo
  A->>A: efêmera, HKDF, AES-GCM, Ed25519
  A->>P: POST /mensagens (envelope)
  P->>S: + identidade
  S->>S: de = CN? id inédito?
  S-->>A: 201
```

Ordem em `enviar`: (0) valida a forma do pacote e baixa e valida a LCR (vencida ou ilegível: interrompe); (1) **fixação antes da cadeia** (ADR-011): se há impressão fixada e ela difere, alerta "chave alterada" e interrompe, salvo `--aceitar-chave-nova` com confirmação explícita; (2) cadeia até a raiz, validade, LCR, EKU e CN = id; (3) assinatura Ed25519, assinatura P-256 e vínculo; (4) só depois de tudo válido, **fixa** a impressão se for a primeira vez (ou atualiza se confirmada); (5) cifra e assina (passos 3-9 do PDF); (6) `POST`. Qualquer falha antes de (5) interrompe sem enviar (AC-009.1-5, 009.7).

### 7.2 Recebimento (Etapa 6, REQ-011/012)

`receber` lista a caixa e, para cada envelope, executa **nesta ordem** (AC-011.1); a primeira falha descarta e para:

| Nº | Verificação | Código | Motivo mostrado | Ataque |
|---|---|---|---|---|
| 0 | forma do envelope e do cabeçalho | `malformado` | "mensagem malformada" | lixo |
| 1 | `para` = usuário | `destinatario_nao_confere` | "destinatário não confere" | redirecionar |
| 2 | pacote do remetente: busca, LCR, cadeia, validade, **chave fixada** | `pacote_remetente_invalido` (subcausa: cadeia, validade, lcr, chave_alterada, vinculo) | "pacote do remetente inválido (<subcausa>)" | troca de chave, certificado revogado |
| 3 | assinatura Ed25519 sobre `cab ‖ nonce ‖ cifrado` | `assinatura_invalida` | "assinatura inválida" | falsificar, adulterar |
| 4 | `momento` entre −7 dias e +5 min | `fora_da_janela` | "mensagem fora da janela de tempo" | mensagem antiga |
| 5 | `id` ausente de `ids_recebidos` | `mensagem_repetida` | "mensagem repetida" | repetir |
| 6 | AES-GCM com `cab` como AAD | `decifragem_falhou` | "não foi possível decifrar" | adulterar o cifrado |

A assinatura é verificada **antes** de decifrar (AC-011.8). Mensagens aceitas: texto mostrado, id e histórico gravados em `estado.enc`, chave derivada zerada. Em todos os casos (aceita ou descartada) o cliente chama `DELETE /mensagens/<armazenamento_id>`, com o `armazenamento_id` do item devolvido por `GET /mensagens` (ADR-013, contrato ajustado pelo ADR-016; o id do cabeçalho continua sendo só o identificador da mensagem para a verificação 5) e grava o motivo técnico no log. Erro mostrado ao usuário: só o motivo; detalhe técnico só no log (AC-012.1/2).

## 8. Os 10 cenários de `atacar` (ADR-008, ADR-015)

`atacar` roda como Eva. Para cenários que exigem uma mensagem legítima de Alice a Bruno, ou a visão de Bruno, ele usa as bibliotecas do cliente com as senhas das vítimas lidas de `MENSAGEIRO_SENHA_ALICE` e `MENSAGEIRO_SENHA_BRUNO` (entregues por `exec -e`): é um **harness de demonstração**, e o ataque em si é o que Eva faz com o próprio certificado ou com o volume do servidor. Saída final por cenário: `[ataque <cenario>] BLOQUEADO — <motivo>` (código 0) ou `[ataque <cenario>] FALHOU — NÃO BLOQUEADO — <detalhe>` (código 1). Cada cenário limpa o que criou.

Critério de recusa do proxy (ADR-008): erro ou alerta TLS, queda de conexão, ou HTTP 400 com `Server: nginx` e corpo de erro de certificado; o motivo informa qual. Qualquer outra resposta é falha.

| # | Cenário | Montagem | Bloqueio esperado |
|---|---|---|---|
| 1 | `sem-certificado` | Conecta com a raiz como âncora e sem certificado de cliente | proxy recusa (TLS ou 400) |
| 2 | `ac-falsa` | Cria AC e certificado `alice` na memória; chave cifrada na tmpfs; conecta | proxy recusa (`ssl_client_certificate`) |
| 3 | `publicar-como-bruno` | Eva (certificado válido) monta pacote com `id=bruno` assinado por ela; `PUT /pacotes/bruno` | servidor 403 `id_diferente_do_cn` |
| 4 | `ler-servidor` | Fixture: Alice→Bruno com texto-isca; lê todos os arquivos de `/simulacao/servidor`; procura o texto-isca (UTF-8 e Base64) e `PRIVATE KEY` | nenhum trecho legível, nenhuma chave |
| 5 | `adulterar` | Fixture; Eva altera 1 byte de `cifrado` no arquivo do servidor; Bruno recebe; repete alterando 1 byte do cabeçalho | Bruno recusa (assinatura inválida) nos dois casos |
| 6 | `redirecionar` | Fixture; Eva move o envelope intacto para a caixa dela: o cliente dela recusa na verificação 1; e altera `para` para `eva` no cabeçalho: recusa na verificação 3 | linha `BLOQUEADO — destinatário não confere`; detalhe cita assinatura, AAD e `info` da HKDF |
| 7 | `repetir` | Fixture; Eva copia o envelope; Bruno recebe e aceita; Eva recoloca a cópia; Bruno recebe | recusado como repetido (verificação 5) |
| 8 | `falsificar` | Envelope `de=alice` assinado com a Ed25519 de Eva: `POST` direto é recusado pelo servidor (403, 1ª camada); depois colocado no volume, Bruno recebe | Bruno recusa por assinatura inválida (verificação 3) |
| 9 | `trocar-chave` | Fixture para Alice fixar Bruno; Eva substitui `pacotes/bruno` pelo pacote dela (guardando o original); Alice tenta `enviar` sem `--aceitar-chave-nova`; restaura o original | alerta de chave alterada; envio interrompido |
| 10 | `revogado` | Exige certificado de Eva já revogado (`revogar.sh --usuario eva`); tenta conectar | proxy recusa pela LCR; se a conexão for aceita, `FALHOU — certificado ainda não revogado` |

Ordem em `testar.sh`: cenários 1 a 9 com Eva válida, depois `revogar.sh`, depois o 10 (Eva deixa de operar).

## 9. Estratégia de testes (REQ-015; ADR-014)

**Idempotência.** `inicializar_pki.sh --recriar` apaga o conteúdo dos volumes da AC, `pki_publico`, `proxy_dados`, `servidor_dados` e `dados_*` por `exec` nos contêineres, recria raiz, intermediária e LCR, reinicia o `proxy` (que gera chave e CSR novos), roda `emitir_servidor.sh` e espera o nginx (AC-015.1). Clone limpo: `gerar_env.sh` → `docker compose up -d --build` → `testar.sh`; se o `.env` não existir, `testar.sh` o gera e roda `docker compose up -d` de novo para aplicar as variáveis (os serviços esperam em vez de falhar quando os segredos faltam).

**`testar.sh` (hospedeiro).** Função `teste "<nome>" <comando>` imprime `OK` ou `FALHOU`, conta aprovados, e no fim imprime `N/M testes aprovados` e sai com código ≠ 0 se algum falhou (AC-015.5/6). Grupos, na ordem:

| Grupo | Verifica | REQ |
|---|---|---|
| Ambiente | 4 serviços em execução; rede; só 8443 publicada; `servidor` sem porta publicada e inacessível do hospedeiro; alias resolve; `servidor` responde do `cliente`; volumes existem | 001 |
| PKI | extensões da raiz, da intermediária e dos certificados (`openssl x509 -text` e `verify -untrusted`); CSR com assinatura adulterada e com `CA:TRUE` recusados; serial; LCR com as duas listas | 002-004 |
| Transporte (do contêiner `ac`, que tem `openssl`) | `s_client`: TLS 1.3, 3 níveis; `-tls1_2` recusado; sem certificado recusado; token inválido e cabeçalhos forjados direto no servidor recusados | 005, 006 |
| Registro | `registrar_usuario.sh` para Alice, Bruno, Eva; arquivo sem texto legível; senha errada com mensagem única; `diretorio` lista Alice e Bruno | 003, 007, 008 |
| Mensagens | Alice→Bruno e Bruno→Alice; envelope no servidor sem o texto; 2 envios do mesmo texto diferentes; byte alterado recusado; remetente forjado recusado | 009-012 |
| Ataques | os 10 cenários, na ordem acima, cada um exigindo `BLOQUEADO` | 013, 014 |
| Unitários | `pytest` dentro do `cliente` | 007-012, 015.8, 018.4 |

**`tests/` (pytest, `[unit]`).** Arquivo de chaves: scrypt n/r/p e sal de 16 B (inspeção do formato), AAD = id, erro genérico. Pacote: campos, duas assinaturas, vínculo, rejeição de adulteração. Envelope: efêmera nova a cada envio, HKDF com `info`, nonce de 12 B, AAD, assinatura sobre `cab‖nonce‖cifrado`, campos e Base64, envelopes distintos. Recebimento: cada uma das verificações 1-6 isolada e a **ordem** (usar casos com duas falhas); assinatura antes da decifragem (decifrador não é chamado se a assinatura falha); `bytearray` zerado; motivos úteis. PKI: cadeia, validade, LCR vencida, revogado. Canonização: mesma saída em ordens diferentes de chaves. Varredura estática: importações só de `cryptography` e biblioteca padrão para cripto (AC-018.4).

**Verificações `[manual]`:** varredura do repositório (sem chave, senha, matrícula nem volume), `git status` limpo de segredos, README com 4 justificativas e limitação de metadados, vídeo (REQ-016/017).

## 10. Segurança

- **LGPD (art. 5º II e 46):** o servidor só vê metadados (de, para, momento, tamanho) e conteúdo cifrado; isso é declarado no README (AC-017.6). Sem dado pessoal real: usuários e domínio são fictícios; a matrícula só no `.env`.
- **OWASP:** controle de acesso quebrado (portões do servidor, token proxy→servidor, CN = id), falhas criptográficas (só `cryptography`/OpenSSL, parâmetros fixos, nonces aleatórios, assinatura antes de decifrar), injeção e travessia de caminho (regex de ids, nome de arquivo gerado, JSON estrito), configuração insegura (TLS 1.3 somente, segredos fora da imagem).
- **Limites declarados (README):** segredos em claro no `.env` e visíveis por `docker inspect`; LCR possivelmente antiga até 30 dias no servidor; Alice, Bruno e Eva dividem o contêiner `cliente` e o volume simulado é rw; o Python não garante apagar a chave derivada; metadados visíveis ao servidor.
- **Fora do que o design cobre:** ataques de canal lateral e comprometimento do hospedeiro.

## 11. Observabilidade e rollback

- **Logs:** cliente em `mensageiro.log` por usuário (evento, código, detalhe técnico, sem texto de mensagem nem chave); nginx e gunicorn em stdout (`docker compose logs`); cada `atacar` imprime a linha-padrão; `testar.sh` imprime `OK`/`FALHOU` e o total (métricas do PRD §5: `testes_resumo`, `ataque_resultado`).
- **Rollback:** laboratório local, sem produção. Reverter é `docker compose down -v` mais `inicializar_pki.sh --recriar`; revogar um certificado é irreversível (emitir novo certificado).

## 12. Riscos

| # | Risco | Impacto | Prob. | Mitigação |
|---|---|---|---|---|
| R1 | O comportamento do nginx com cliente rejeitado (400 ou alerta pós-handshake em TLS 1.3) difere do esperado e o `requests` lança erro em vez de devolver 400 | Alto (REQ-005, 013) | Média | Critério do ADR-008 aceita ambos; testar cedo com `s_client` e `requests`; versão do nginx fixada |
| R2 | LCR vencida bloqueia todos, ou o nginx não relê a LCR | Alto (REQ-004, 005) | Média | `revogar.sh` com `nginx -s reload`; teste de renovação; LCR da raiz de 3650 d |
| R3 | Re-serialização do cabeçalho diverge entre emissor e receptor | Alto (REQ-010, 011) | Baixa | Função única `canonizar`, validação estrita, teste de ordem de chaves |
| R4 | `cryptography` fixada não funciona em `python:3.12-slim` ou `verify_directly_issued_by` não aceita a ICP de laboratório | Médio | Média | Validar na fase 1; fallback: comparar assinatura da folha manualmente com a chave pública do emissor, ainda por `cryptography` |
| R5 | `/dev/shm` indisponível ou pequeno no `cliente` | Médio | Baixa | Padrão do Docker é 64 MiB; teste na fase 1 |
| R6 | Terminadores de linha CRLF quebram `.sh` no contêiner | Médio | Média (Windows) | `.gitattributes` com `eol=lf`; Dockerfile não copia scripts do hospedeiro com CRLF |
| R7 | Clone limpo sem `.env` ou sem matrícula impede o AC-015.7 | Médio | Média | Fluxo de `gerar_env.sh` descrito em §9; matrícula `000000` de reserva com aviso `[PREMISSA]` |
| R8 | Relógio ou fuso desalinhado quebra a janela de tempo | Baixo | Baixa | Tudo em UTC, mesmo hospedeiro |
| R9 | Compartilhar o contêiner `cliente` enfraquece o isolamento Alice/Bruno/Eva | Baixo (laboratório) | Alta | Limitação declarada; chaves protegidas por senha por usuário |

## 13. Plano de implementação (fases; tarefas ficam para o `tasks.md`)

1. **Base e riscos:** compose vazio, Dockerfiles, `requirements.txt`, `.gitignore`/`.gitattributes`, `gerar_env.sh`; provas rápidas de R4 e R5 (REQ-001, 018).
2. **AC:** `criar_raiz`, `criar_intermediaria`, `emitir` (recusas), `revogar`, `gerar_lcr`, `inicializar_pki.sh` (REQ-002, 003, 004).
3. **Proxy e servidor:** nginx, entrypoint, `emitir_servidor.sh`; API com portões; prova de R1 e R2 (REQ-005, 006, 008 parcial).
4. **Cliente base:** `cripto.py` (arquivo de chaves, canonização, pacote), `pki.py`, `rede.py`; `registrar`, `instalar-certificado`, `publicar`, `diretorio` com testes unitários (REQ-007, 008).
5. **Mensagens:** `enviar`, `receber`, TOFU, `estado.enc`, log (REQ-009 a 012).
6. **Ataques:** `ataques.py` com os 10 cenários (REQ-013, 014).
7. **Testes:** `testar.sh`, `inicializar_pki.sh --recriar`, pytest completo (REQ-015).
8. **README, varredura de segredos e roteiro de vídeo** com os 10 blocos (REQ-016, 017, 018); ensaio.

## 14. Alternativas, dependências e questões em aberto

- Alternativas: ver ADR-001 a ADR-015 (cada um traz o porquê-não).
- Dependências: Docker e Docker Compose no hospedeiro; Git Bash no Windows; imagens `python:3.12-slim`, nginx e debian slim com tag fixa.
- `[PRECISA CLAREZA]` (não bloqueiam): matrícula do aluno para o CN da raiz (Q-14); confirmação do professor de que HTTP 400 conta como recusa (D2); conferência visual das tabelas do PDF (D1); versões exatas dos pacotes Python.

## 15. Fechamento

- **Rastreabilidade:** Consome REQ-001 a REQ-018 e suas ACs (PRD v1.0.0); ADR-001 a ADR-015; RFC-001 e RFC-002. Emite o mapa REQ→componente (§6.1, com as tags do PRD), os contratos da API (§4.5), os formatos (§5), os fluxos (§7, §8) e a estratégia de testes (§9).
- **Constitution check:** sem `constitution.md`; nada a checar.
- **Próximo passo:** skill `spec` para gerar `tasks.md` (C-006), seguindo as fases de §13 e carregando o mapa REQ→componente, as tags de teste e os contratos.
