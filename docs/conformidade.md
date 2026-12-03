# Matriz de conformidade com o enunciado (T-028)

Para cada item do enunciado do Projeto Final: a evidência (teste ou AC, comando, saída, bloco do vídeo) e o status
`OK`, `FALHOU` ou `PENDENTE` (com o motivo). Sem matrícula, senha nem chave neste arquivo.

## Como ler e como repetir

- **Fonte dos itens:** `docs/visao-geral.md` §1.3, §1.4 e §2.2 a §2.4, que reproduz o enunciado (PDF §3 a §17). O PDF foi lido por
  extração de texto e algumas tabelas foram reconstruídas (p. 2–3, 12, 15–16 e 18). As das p. 2–3, 15–16 e 18 foram **conferidas
  visualmente pela pessoa em 2026-12-01, sem correção**. **A p. 12 continua pendente de conferência visual**; se alguma
  linha mudar, a matriz muda junto.
- **Nomes de teste:** `AC_NNN_M` é o prefixo de um teste do `testar.sh` (`./testar.sh --so AC_005_5` roda só ele; `[unit]` indica
  teste `pytest`). `T-0xx` é a tarefa. Os testes e2e rodam com a pilha no ar.
- **Execução de referência (clone limpo, `docs/validacao-clone-limpo.md`, commit `6f5bb6b`):** `./testar.sh` → **93/93 testes
  aprovados** (saída 0); `docker compose exec -T cliente python -m pytest -q tests` → **222 passaram**; guia do vídeo seguido
  bloco a bloco sem falha de comando. Ensaio dos 10 blocos: `docs/ensaio-video-log.md`.
- **Comandos para repetir tudo:**

```
$ scripts/gerar_env.sh && docker compose up -d --build
$ ./testar.sh                                                         # 93/93
$ docker compose exec -T cliente python -m pytest -q tests            # 222 passed
$ ./testar.sh --so AC_015_7                                           # clone limpo automatizado (pilha isolada)
```

**Legenda:** OK = existe evidência que pode ser repetida e ela passou. PENDENTE = depende de uma ação da pessoa ou de algo que não
pôde ser verificado aqui (o motivo está na linha). FALHOU = evidência reprovada (nenhum item nesta data).

---

## Etapa 1 — Ambiente Docker (peso 5%)

| # | Item do enunciado | Evidência | Status |
|---|---|---|---|
| E1.1 | `docker compose up -d` sobe tudo e `docker compose ps` mostra os 4 serviços | `AC_001_1`; `AC_015_7` (clone limpo com `up -d --build`); vídeo bloco 2 | OK |
| E1.2 | De dentro do `cliente`, o `servidor` responde pelo nome | `AC_001_6` (resolução); `AC_006_2` (a partir do `cliente`, `http://servidor:8000` devolve 403 JSON: responde) | OK |
| E1.3 | Do hospedeiro, o `servidor` não é alcançável | `AC_001_7` (sem porta publicada, `127.0.0.1:8000` recusa, nome não resolve); vídeo bloco 2 | OK |

## Etapa 2 — ICP (peso 15%)

| # | Item | Evidência | Status |
|---|---|---|---|
| E2.1 | Raiz ECDSA P-384, autoassinada, 10 anos | `AC_002_1`; vídeo bloco 3 (`secp384r1`, 384 bit, `Not After` 2036) | OK |
| E2.2 | Raiz com `basicConstraints critical CA:TRUE` e `keyUsage critical keyCertSign, cRLSign` | `AC_002_2`, `AC_002_3` | OK |
| E2.3 | CN `AC Raiz Mensageiro <matrícula>` | `AC_002_4` (matrícula lida do ambiente); vídeo bloco 3 mostra o CN | OK |
| E2.4 | Intermediária ECDSA P-256, emitida pela raiz, `CA:TRUE, pathlen:0` | `AC_002_5`; vídeo bloco 3 | OK |
| E2.5 | Depois da intermediária, os scripts rotineiros não usam a chave da raiz | `AC_002_6` (busca a chave da raiz só nos scripts de criação) | OK |
| E2.6 | Servidor emitido pela intermediária a partir de CSR, SAN `DNS:mensageiro.lab`, `serverAuth`, 90 dias | `AC_003_1`, `AC_003_2`, `AC_003_3`, `AC_003_4` | OK |
| E2.7 | Usuários com `clientAuth`, CN = id e e-mail no SAN | `AC_003_5`, `AC_003_6`, `AC_003_7` | OK |
| E2.8 | Par de chaves do usuário gerado no `cliente`; só o CSR vai à AC | `AC_003_8`, `AC_018_7` | OK |
| E2.9 | Recusa de CSR com assinatura inválida (prova de posse) | `AC_004_1` (assinatura adulterada); também chave fora de P-256 e CN ≠ id | OK |
| E2.10 | Recusa de CSR que pede `CA:TRUE` | `AC_004_2` | OK |
| E2.11 | Base de emitidos e revogação por número de série com nova LCR | `AC_004_3`, `AC_004_4` (por serial, por usuário, serial inexistente), `AC_004_5` (LCR com raiz e intermediária); vídeo bloco 8 | OK |
| E2.12 | Verificação: `openssl verify -CAfile raiz.pem -untrusted intermediaria.pem <cert>` dá OK para servidor e usuários | `AC_003_9` | OK |
| E2.13 | Verificação: `openssl x509 -text` mostra as extensões | `AC_003_10`; vídeo bloco 3 (raiz, intermediária) e bloco 5 (certificado de Alice) | OK |
| E2.14 | Verificação: um CSR adulterado é recusado | `AC_004_1` | OK |
| E2.15 | Chaves da AC protegidas por senha (regra §4) | `AC_002_7` (cabeçalho cifrado; não abre com senha errada); vídeo bloco 3 | OK |

## Etapa 3 — HTTPS com mTLS (peso 10%)

| # | Item | Evidência | Status |
|---|---|---|---|
| E3.1 | nginx escuta em 8443 com certificado do servidor e intermediária | `AC_005_1` | OK |
| E3.2 | `ssl_protocols TLSv1.3` (TLS 1.2 e 1.1 recusados) | `AC_005_2` (TLS 1.3), `AC_005_4` (alerta de versão); vídeo bloco 4 | OK |
| E3.3 | `ssl_verify_client on`, cadeia da AC como `ssl_client_certificate`, `ssl_verify_depth 2` | `AC_005_5`, `AC_005_6`; `AC_006_1` lê a configuração efetiva (`nginx -T`) | OK |
| E3.4 | `ssl_crl` com as LCRs da raiz e da intermediária | `AC_005_8` (revogado recusado após o reload), `AC_004_5` (duas LCRs); vídeo bloco 8 | OK |
| E3.5 | Repasse de `$ssl_client_verify`, `$ssl_client_s_dn`, `$ssl_client_serial`; o servidor recusa o que não for `SUCCESS` | `AC_006_1` (cinco cabeçalhos definidos pelo nginx; os forjados não valem), `AC_006_2` (≠ `SUCCESS`), `AC_006_3` (sem cabeçalho, CN ≠ DN) | OK |
| E3.6 | O cliente confia só na raiz (`verify=raiz.pem`) e apresenta o certificado do usuário | `AC_005_9` e `[unit]` `test_AC_005_9_sessao_confia_so_na_raiz_e_apresenta_o_certificado` | OK |
| E3.7 | Verificação: sem certificado é recusado (HTTP 400) | `AC_005_5`; `AC_013_1`; vídeo bloco 4 (`400 No required SSL certificate was sent`, e `curl` do hospedeiro com `--ssl-no-revoke`) | OK |
| E3.8 | Verificação: certificado de outra AC é recusado | `AC_005_6`; `AC_013_2` | OK |
| E3.9 | Verificação: certificado de Alice é aceito | `AC_005_7`; vídeo bloco 4 (passo 4: `HTTP/1.1 200 OK`). O enunciado cita `curl`; os testes e o vídeo usam `openssl s_client` dentro do `ac` porque o `curl` do Windows (Schannel) não aceita certificado de cliente em PEM | OK |
| E3.10 | Verificação: `s_client` mostra TLS 1.3 e cadeia de três níveis | `AC_005_2`, `AC_005_3`; vídeo bloco 4 (`depth=2/1/0`, `New, TLSv1.3`) | OK |
| E3.11 | Verificação: acesso ao servidor pelo hospedeiro, sem o proxy, impossível | `AC_001_7`; `AC_006_2` (sem o token do proxy o servidor recusa) | OK |
| E3.12 | Chave do servidor protegida por senha (regra §4) | verificado na T-028, na prática: a chave do `proxy` começa com cabeçalho cifrado, não abre com senha errada, abre com a do ambiente, e o `ssl_password_file` fica em tmpfs (`/dev/shm/proxy`); o token do proxy não está no volume. Comandos: `docker compose exec -T proxy sh -c 'head -1 /proxy/dados/servidor.key'`, `openssl pkey -in /proxy/dados/servidor.key -noout -passin ...`, `grep -n ssl_password_file /etc/nginx/nginx.conf`. Parte coberta por `AC_015_1_primeira_subida_do_proxy_serve_tls_com_o_certificado_novo` (abre a chave com a senha do ambiente). **Sem teste automatizado que afirme o cabeçalho cifrado da chave do proxy** | OK (evidência manual repetível) |

## Etapa 4 — Chaves dos usuários e proteção em repouso (peso 10%)

| # | Item | Evidência | Status |
|---|---|---|---|
| E4.1 | `registrar` gera 3 pares: P-256, Ed25519 e X25519 | `AC_007_1` | OK |
| E4.2 | Privadas em um arquivo único cifrado | `AC_007_2` | OK |
| E4.3 | AES-256-GCM, scrypt n=2^15 r=8 p=1, sal aleatório de 16 B, id como AAD | `[unit]` `test_AC_007_3_aes256_gcm`, `test_AC_007_4_scrypt_n15_r8_p1`, `test_AC_007_5_sal_16_bytes_aleatorios`, `test_AC_007_6_id_como_aad` | OK |
| E4.4 | Senha errada: erro claro, sem revelar se o arquivo existe nem qual parte falhou | `[unit]` `test_AC_007_8_mesma_mensagem_em_todas_as_falhas` ("Não foi possível abrir as chaves.") | OK |
| E4.5 | Pacote público em JSON com id, Ed25519, X25519, certificado e data | `[unit]` `test_AC_008_1_campos_do_pacote` | OK |
| E4.6 | Pacote assinado com Ed25519 e vinculado ao certificado (assinatura P-256) | `[unit]` `test_AC_008_2_...`, `test_AC_008_3_vinculo_ed25519_ao_certificado`; `test_AC_015_8_*` (forma e assinaturas) | OK |
| E4.7 | O servidor só aceita publicar se CN do mTLS = id do pacote | `AC_008_4` (aceita), `AC_008_5` (recusa 403 `id_diferente_do_cn`) | OK |
| E4.8 | Verificação: arquivo de chaves sem trecho legível | `AC_007_7`; `[unit]` `test_AC_007_7_sem_trecho_legivel`; vídeo bloco 5 (393 B, nada legível) | OK |
| E4.9 | Verificação: senha errada é recusada | `[unit]` `test_AC_007_8_*`; `AC_002_7` (AC) | OK |
| E4.10 | Verificação: o diretório lista Alice e Bruno | `AC_008_6`; vídeo bloco 5 (`diretorio`) | OK |
| E4.11 | Verificação: Eva publicando como `bruno` é recusada | `AC_008_5`; `AC_013_3`; vídeo bloco 7 | OK |
| E4.12 | Chave P-256 nunca em claro no disco durante a sessão | `AC_007_9` | OK |

## Etapa 5 — Envio E2EE (peso 20%)

| # | Item | Evidência | Status |
|---|---|---|---|
| E5.1 | Validar o pacote do destinatário: cadeia até a raiz, validade, LCR, assinatura e vínculo; falha interrompe o envio | `AC_009_1` (cadeia), `AC_009_2` (validade), `AC_009_3` (LCR); `[unit]` `test_AC_009_4_assinatura_do_pacote_invalida_interrompe`, `test_AC_009_5_vinculo_ed25519_certificado_invalido_interrompe` | OK |
| E5.2 | TOFU: SHA-256 das chaves de Bruno; se mudarem, alerta e confirmação explícita | `AC_009_6`, `AC_009_7`; `AC_014_6` (`trocar-chave`); vídeo bloco 6 (`primeiro contato ... chaves fixadas`) | OK |
| E5.3 | X25519 efêmera nova a cada envio, descartada | `[unit]` `test_AC_010_1_efemera_nova_a_cada_envio_e_descartada` | OK |
| E5.4 | HKDF-SHA256, sal de 16 B, `info` com protocolo, remetente e destinatário, 32 B | `[unit]` `test_AC_010_2_hkdf_sha256_sal_16_info_e_32_bytes` | OK |
| E5.5 | Cabeçalho com versão, de, para, id de 16 B, momento, efêmera pública e sal | `[unit]` `test_AC_010_3_cabecalho_com_os_campos` | OK |
| E5.6 | AES-256-GCM, nonce de 12 B, cabeçalho como AAD | `[unit]` `test_AC_010_4_aes256gcm_nonce_12_e_cabecalho_como_aad` | OK |
| E5.7 | Ed25519 sobre `cabecalho ‖ nonce ‖ cifrado` | `[unit]` `test_AC_010_5_assinatura_ed25519_sobre_cab_nonce_cifrado` | OK |
| E5.8 | Envelope em JSON com binários em Base64 | `[unit]` `test_AC_010_6_campos_do_envelope_e_base64_estrito` | OK |
| E5.9 | Verificação: o envelope armazenado não contém o texto | `AC_010_7`; `AC_014_1` (`ler-servidor`); vídeo bloco 6 (`código do grep: 1`) | OK |
| E5.10 | Verificação: o mesmo texto enviado duas vezes gera envelopes diferentes | `[unit]` `test_AC_010_8_dois_envios_do_mesmo_texto_diferem_em_tudo` | OK |
| E5.11 | Verificação: o servidor só aceita se o remetente do cabeçalho = CN do mTLS | `AC_010_9` (403 `remetente_diferente_do_cn`); `AC_014_5` (`falsificar`) | OK |
| E5.12 | README com as 4 justificativas (X25519 efêmera; cabeçalho como AAD e não cifrado; assinar o cifrado; remetente e destinatário no `info`) | `README.md`, seção "Justificativas de projeto (Etapa 5)": os títulos "Por que a X25519 é efêmera", "Por que o cabeçalho vai como AAD e não é cifrado", "Por que se assina o cifrado e não o texto claro" e o título "Por que remetente e destinatário entram no info da HKDF" | OK |

## Etapa 6 — Recebimento e proteção contra repetição (peso 15%)

| # | Item | Evidência | Status |
|---|---|---|---|
| E6.1 | Verificação 1: destinatário do cabeçalho = o próprio usuário | `[unit]` `test_AC_011_2_destinatario_diferente_descarta`; `AC_014_3` (`redirecionar`) | OK |
| E6.2 | Verificação 2: pacote do remetente válido e chave fixada | `[unit]` `test_AC_011_1_cada_verificacao_descarta_com_o_codigo_da_tabela`; `AC_011_3`; `AC_014_6` | OK |
| E6.3 | Verificação 3: assinatura Ed25519 confere | `[unit]` `test_AC_011_4_assinatura_ed25519_que_nao_confere_descarta`; `AC_014_5` | OK |
| E6.4 | Verificação 4: carimbo de tempo dentro da janela (+5 min / −7 dias) | `[unit]` `test_AC_011_5_janela_de_tempo` | OK |
| E6.5 | Verificação 5: id ainda não recebido (replay) | `[unit]` `test_AC_011_6_id_ja_registrado_e_repetida`; `AC_014_4` (`repetir`) | OK |
| E6.6 | Verificação 6: decifragem GCM com o cabeçalho como AAD | `[unit]` `test_AC_011_7_decifragem_gcm_com_aad_que_falha_descarta` | OK |
| E6.7 | Ordem das verificações provada com casos de duas falhas | `[unit]` `test_AC_011_1_ordem_provada_com_duas_falhas` | OK |
| E6.8 | Verificar a assinatura antes de decifrar | `[unit]` `test_AC_011_8_assinatura_e_verificada_antes_de_decifrar` (o decifrador não é chamado se a assinatura falha) | OK |
| E6.9 | Apagar da memória a chave derivada | `[unit]` `test_AC_012_3_chave_derivada_e_zerada` (melhor esforço; limite do Python declarado no README) | OK |
| E6.10 | Confirmar o recebimento ao servidor, que remove o envelope | `AC_011_9` (caixa de Bruno volta a 0 após `receber`) | OK |
| E6.11 | Mensagens decifradas só em arquivo cifrado | `AC_012_4`; `[unit]` `test_historico_e_estado_guardam_so_cifrado` | OK |
| E6.12 | Erros úteis ao usuário e detalhes técnicos no log | `[unit]` `test_AC_012_1_motivos_em_termos_uteis`; `AC_012_2` | OK |
| E6.13 | Verificação: Bruno lê a mensagem de Alice | `AC_011_9`; `AC_015_3`; vídeo bloco 6 | OK |
| E6.14 | Verificação: o reenvio é recusado como repetido | `AC_014_4`; `[unit]` `test_AC_011_6_*`; vídeo bloco 7 | OK |
| E6.15 | Verificação: 1 byte alterado leva à recusa | `AC_011_10`; `AC_014_2` (`adulterar`) | OK |
| E6.16 | Verificação: Eva não decifra o que é de Bruno | `AC_011_11` | OK |

## Etapa 7 — A atacante Eva (peso 10%)

| # | Cenário | Evidência | Status |
|---|---|---|---|
| E7.1 | `sem-certificado` | `AC_013_1`; vídeo bloco 7 | OK |
| E7.2 | `ac-falsa` | `AC_013_2`; vídeo bloco 7 | OK |
| E7.3 | `publicar-como-bruno` | `AC_013_3`; vídeo bloco 7 | OK |
| E7.4 | `ler-servidor` | `AC_014_1`; vídeo bloco 7 | OK |
| E7.5 | `adulterar` | `AC_014_2`; vídeo bloco 7 | OK |
| E7.6 | `redirecionar` com `BLOQUEADO — destinatário não confere` | `AC_014_3` (exige o trecho exato); vídeo bloco 7 | OK |
| E7.7 | `repetir` | `AC_014_4`; vídeo bloco 7 | OK |
| E7.8 | `falsificar` | `AC_014_5`; vídeo bloco 7 | OK |
| E7.9 | `trocar-chave` | `AC_014_6`; vídeo bloco 7 | OK |
| E7.10 | `revogado` (depois de revogar a Eva) | `AC_013_4` (revoga a Eva e exige `BLOQUEADO ... pela LCR`; o controle sem revogação dá `FALHOU — NÃO BLOQUEADO`); vídeo bloco 8 | OK |
| E7.11 | Cada cenário termina em linha clara `[ataque <cenário>] BLOQUEADO — ...` e cenário desconhecido lista os 10 | `AC_013_*`, `AC_014_*` (exigem a linha e o código 0); `AC_014_7` (lista 10, código 2) | OK |
| E7.12 | Os cenários que exigem privilégio de servidor acessam o volume do servidor | `AC_014_1` a `AC_014_6` (volume em `/simulacao/servidor`, ADR-015) | OK |

## Etapa 8 — Testes automatizados (peso 5%)

| # | Item | Evidência | Status |
|---|---|---|---|
| E8.1 | `testar.sh` recria a AC do zero | `AC_015_1` (preparação no início da execução completa, `inicializar_pki.sh --recriar`; roda duas vezes e a raiz muda) | OK |
| E8.2 | Registra Alice, Bruno e Eva | `AC_015_2` | OK |
| E8.3 | Troca mensagens nos dois sentidos | `AC_015_3` | OK |
| E8.4 | Executa todos os cenários da Etapa 7 | `AC_015_4` (os 10, na ordem, cada um exigindo `BLOQUEADO`) | OK |
| E8.5 | Cada teste imprime `OK` ou `FALHOU` | saída do `testar.sh` (93 linhas `OK`/`FALHOU`); gate da T-020: com um cenário sabotado o script imprime `FALHOU` e sai com 1 | OK |
| E8.6 | Ao final, imprime o total de aprovados | `93/93 testes aprovados` (saída 0); sai ≠ 0 se algum falhar ou se o filtro não achar teste (`./testar.sh --so AC_999`) | OK |
| E8.7 | `pytest` para `cripto.py` | `[unit]` 222 testes passam; `AC_015_8` (63) e `AC_018_4` (21) | OK |
| E8.8 | Verificação: do clone limpo, `docker compose up -d --build` + `./testar.sh` sem intervenção manual e com todos aprovados | `AC_015_7` (automatizado, pilha isolada); `docs/validacao-clone-limpo.md` (93/93 e 222 no commit `6f5bb6b`); a única ação manual é gerar o `.env` | OK |

## Regras de arquitetura (§4)

| # | Regra | Evidência | Status |
|---|---|---|---|
| A1 | O `servidor` não expõe porta fora da rede interna | `AC_001_3`, `AC_001_4`, `AC_001_7` | OK |
| A2 | A chave da raiz serve apenas para emitir a intermediária | `AC_002_6` (a chave da raiz só aparece nos scripts de criação, `criar_raiz.sh` e `criar_intermediaria.sh`; `emitir.sh` e `gerar_lcr.sh` usam só a da intermediária) | OK |
| A3 | Nenhuma chave privada de usuário sai do contêiner ou volume do cliente | `AC_018_7`, `AC_003_8`; varredura dos volumes `ac`, `proxy`, `servidor` e `pki_publico` sem cabeçalho de chave em claro (T-028: 0 em cada) | OK |
| A4 | Toda chave privada gravada em disco é protegida por senha | AC: `AC_002_7`; usuário: `AC_007_7`, `AC_007_9`; servidor (chave no `proxy`): E3.12 | OK |
| A5 | O servidor guarda apenas dados públicos ou cifrados | `AC_018_6`; `AC_014_1`; `AC_010_7` | OK |
| A6 | `ac` não conhece chaves privadas dos usuários e não participa das mensagens | `AC_003_8` (só o CSR vai à AC) | OK |
| A7 | `proxy` valida o certificado do cliente, aplica a LCR e repassa a identidade; não interpreta as mensagens | `AC_005_5` a `AC_005_8`, `AC_006_1` | OK |
| A8 | `servidor` autoriza pela identidade do proxy e não tem chave capaz de decifrar ou assinar | `AC_006_2`, `AC_006_3`, `AC_010_9`, `AC_018_6` (sem `cryptography`, sem segredos de usuário) | OK |
| A9 | `cliente` valida chaves alheias e não confia no servidor para nada de conteúdo | `AC_009_1` a `AC_009_3`, `AC_011_3`, `AC_014_5` (o próprio servidor adulterado não passa pelo cliente) | OK |
| A10 | Chave AES derivada só em memória; efêmera descartada | `[unit]` `test_AC_010_1_*`, `test_AC_012_3_*` | OK |
| A11 | Limitação de metadados declarada | `README.md`, seção "Limitação de metadados" (proxy e servidor veem remetente, destinatário, horário e tamanho); vídeo bloco 6 mostra o cabeçalho em claro no servidor | OK |

## Regras do compose (§7)

| # | Regra | Evidência | Status |
|---|---|---|---|
| C1 | Os 4 serviços na rede `mensageiro` | `AC_001_2` | OK |
| C2 | Só a 8443 do `proxy` publicada; `servidor` com `expose` | `AC_001_3`, `AC_001_4`; `docker-compose.yml` (`"${PORTA_PROXY:-8443}:8443"` no `proxy`; `expose: 8000` no `servidor`); vídeo bloco 2 (`docker compose ps`) | OK |
| C3 | Alias `mensageiro.lab` no `proxy`, coincidente com o SAN do servidor | `AC_001_5`, `AC_003_2` | OK |
| C4 | Volumes nomeados para AC, servidor e cada usuário | `AC_001_9` (`ac_dados`, `servidor_dados`, `dados_alice`, `dados_bruno`, `dados_eva`) | OK |
| C5 | `cliente` com `command: sleep infinity`, usado com `docker compose exec` | `AC_001_8` | OK |
| C6 | Imagens Python partem de `python:3.12-slim`, com versões fixadas em `requirements.txt` | `git grep -n "^FROM" -- '*Dockerfile'` → `servidor` e `cliente` em `python:3.12-slim` (`ac` em `debian:bookworm-slim`, `proxy` em `nginx:1.29-bookworm`); `servidor/requirements.txt`: `flask==3.1.3`, `gunicorn==27.0.1`; `cliente/requirements.txt`: `cryptography==50.0.2`, `requests==2.34.2`, `pytest==9.2.0` | OK |
| C7 | Chaves e senhas fora da imagem e do repositório (volumes e `.env` fora do Git) | `git grep -n "^COPY" -- '*Dockerfile'` só copia código, perfis, scripts e `requirements.txt`; `.gitignore` cobre `.env`, `volumes/`, `*.key`, `*.pem`, `Outras Atividades/` e o PDF; `AC_006_1` (token fora das imagens e do ambiente do `cliente`); `docs/validacao-clone-limpo.md` (varredura do repositório e do histórico: nada encontrado) | OK |

## Vídeo (§15): os 10 blocos

Cada linha confere se o bloco tem comando próprio, executável e ensaiado. A gravação em si está nas linhas V11 a V16.

| # | Bloco | Evidência (ensaio em `docs/ensaio-video-log.md`; seguido ao pé da letra em `docs/validacao-clone-limpo.md`; roteiro em `docs/guia-video.md`) | Status |
|---|---|---|---|
| V1 | 1 Apresentação (≤ 1 min): nome, matrícula, arquitetura com o `docker-compose.yml` | `ls`, `head -30 docker-compose.yml`; a matrícula é dita em voz alta (não escrita em arquivo) | OK |
| V2 | 2 Subida: `docker compose up -d --build` de estado limpo e `docker compose ps` | `gerar_env.sh`, `up -d --build`, `ps` (4 `Up`, só `proxy` com `0.0.0.0:8443->8443/tcp`); tempo do build sem cache não medido (ver V15) | OK |
| V3 | 3 AC: raiz e intermediária; `openssl x509 -text` de um certificado de usuário | `inicializar_pki.sh`, `x509 -text` da raiz e da intermediária; o do usuário vem no fim do bloco 5 (o usuário só existe depois do registro; ver a nota de ordem no guia) | OK |
| V4 | 4 HTTPS/mTLS: sem certificado (recusado), com certificado (aceito), versão do TLS | `docker compose exec -T ac sh < b4_ac.sh` (400, TLS 1.3 com 3 níveis, TLS 1.2 recusado, 200) | OK |
| V5 | 5 Registro de Alice e Bruno; arquivo de chaves cifrado | `registrar_usuario.sh`, `ls -l`, leitura de `chaves.enc` (nada legível), `diretorio` | OK |
| V6 | 6 Mensagens: Alice→Bruno; envelope no servidor sem o texto; Bruno lê; Bruno responde | `enviar`, `ls -R caixas`, `cat` do envelope, `grep` (código 1), `receber`, `enviar`, `receber`, `historico` | OK |
| V7 | 7 Ataques: os cenários da Etapa 7, comentando cada mecanismo | `atacar` nos cenários 1 a 9 e o nome desconhecido (lista 10) | OK |
| V8 | 8 Revogação: revogar Eva e nova tentativa de conexão | `revogar.sh --usuario eva`, `atacar revogado`, serial na LCR da intermediária | OK |
| V9 | 9 Testes: execução completa do `testar.sh` | `./testar.sh` → 93/93 em 471 s | OK |
| V10 | 10 Código: funções de envio e de recebimento em `cripto.py`, comentadas | `grep -n`, `wc -l`, `sed -n` de `montar_envelope` (linha 367) e `abrir_envelope` (linha 475) | OK |

### Regras de gravação e do roteiro

| # | Regra | Evidência / motivo | Status |
|---|---|---|---|
| V11 | Os comandos são executados de fato, sem montar trechos de execuções diferentes | vídeo https://youtu.be/6-C5wKQIXT0: uma única gravação contínua feita pela pessoa, sem trechos de execuções diferentes; a única edição foi a velocidade (ver V12) | OK |
| V12 | Duração entre 10 e 15 min | vídeo https://youtu.be/6-C5wKQIXT0: 10 min 14 s (613,6 s). A gravação original tinha 8 min 11 s e foi publicada com a velocidade reduzida para 0,80x (áudio sem mudança de tom), sem cortes nem montagem | OK |
| V13 | Captura de tela com narração, sem precisar aparecer na câmera; terminal em fonte legível | vídeo https://youtu.be/6-C5wKQIXT0: captura de tela com narração, gravação feita pela pessoa | OK |
| V14 | Matrícula dita no vídeo e não escrita em arquivo versionado | `docs/guia-video.md` só diz "dizer a matrícula"; varredura do repositório e do histórico sem a matrícula (`docs/validacao-clone-limpo.md`) | OK |
| V15 | Pontos do roteiro ainda não verificados (tempo do `up --build` sem cache; comandos no PowerShell; senha digitada com teclado; matrícula real no `.env`) | listados em `docs/validacao-clone-limpo.md` (G2, G3, G5, G6); conferidos na gravação feita pela pessoa | OK — gravação feita pela pessoa |
| V16 | Bloco 4 do guia reproduz o que foi executado | C-026: o `b4_ac.sh` do guia ganhou os filtros (`grep`) e foi executado numa pilha própria; a saída ficou em cerca de 20 linhas e mostra TLSv1.3, cadeia de 3 níveis com `Verification: OK`, HTTP 400 sem certificado, recusa do TLS 1.2 e HTTP 200 com certificado | OK |

## Entregáveis (§16)

| # | Entregável | Evidência | Status |
|---|---|---|---|
| D1 | Repositório sem chaves privadas, senhas nem volumes de dados | `git ls-files` sem `.env`, `.key`, `.pem`, PDF, volumes nem material pessoal (85 arquivos); nenhum corpo de chave na árvore nem no histórico; sem termos proibidos nem coautoria; `docs/validacao-clone-limpo.md` | OK |
| D2 | `README.md` com instruções para subir e testar | seções "Como subir", "Como usar" e "Como testar" do `README.md`; comandos conferidos na validação | OK |
| D3 | `README.md` com as 4 justificativas da Etapa 5 | E5.12 | OK |
| D4 | `README.md` com a limitação de metadados | A11 | OK |
| D5 | Vídeo (YouTube não listado, Drive ou OneDrive, com permissão de visualização) e o link | https://youtu.be/6-C5wKQIXT0, publicado no YouTube como não listado; link também no `README.md`, no `docs/guia-video.md` e no `docs/roteiro-simples.md` | OK |

## Regras gerais (§17)

| # | Regra | Evidência | Status |
|---|---|---|---|
| G1 | Toda operação criptográfica usa bibliotecas consolidadas (`cryptography`, OpenSSL); nada de algoritmo à mão | `[unit]` `test_AC_018_4_codigo_do_cliente_so_importa_cryptography_e_biblioteca_padrao` (varredura estática de importações; reprova outras bibliotecas e `hashlib` fora de SHA-2), `test_AC_018_4_requirements_do_cliente_sem_outra_biblioteca_de_criptografia`; o servidor não faz criptografia (`AC_018_6`); a AC usa o OpenSSL | OK |
| G2 | Recomenda-se `pytest` para as funções de `cripto.py` | E8.7 (222 testes) | OK |
| G4 | Esta matriz coincide com o PDF nas tabelas das p. 2–3, 15–16 e 18 (os itens vêm de `docs/visao-geral.md`, que as reconstruiu a partir do texto extraído) | `docs/visao-geral.md` | OK — conferido pela pessoa em 2026-12-01 |
| G4a | Idem, para a tabela da p. 12 | `docs/visao-geral.md` | PENDENTE — a pessoa confere a p. 12 visualmente contra o PDF |
| G3 | O que não aparece no vídeo não conta como entregue | `docs/guia-video.md` cobre os 10 blocos, cada um com o comando que o mostra; vídeo gravado e publicado em https://youtu.be/6-C5wKQIXT0 (V11 a V13 e D5) | OK |

## Resumo

| Status | Itens |
|---|---|
| OK | 133 |
| PENDENTE | 1 (G4a) |
| Total de itens | 134 |
| FALHOU | 0 |

Vídeo gravado e publicado em https://youtu.be/6-C5wKQIXT0 (C-043). O único item `PENDENTE` é a conferência visual da
tabela da p. 12 do PDF, que só a pessoa pode fazer. Nenhum item `FALHOU`.

## Ressalvas (fora da matriz)

- **Guia do bloco 4 (V16, achado na T-025) — corrigido na C-026:** o `b4_ac.sh` do guia passou a ter os filtros (`grep`) e
  foi executado de verdade; o `docs/ensaio-video-log.md` (dono: Mercúrio) mantém o script sem filtros, e o guia é a versão
  a seguir na gravação.
- **Comando de ensaio vs. `curl`:** o enunciado fala em `curl` com certificado de cliente; os testes e o roteiro usam
  `openssl s_client` dentro do `ac` (E3.9). O `curl` sem certificado foi executado do hospedeiro e deu HTTP 400.
- **E3.12:** a prova de que a chave do `proxy` é cifrada foi feita à mão e é repetível, mas não está num teste automatizado.
  Recomenda-se um teste futuro (cabeçalho cifrado da chave do servidor); não bloqueia a entrega.
- **Tabelas do PDF reconstruídas:** ver "Como ler e como repetir".
