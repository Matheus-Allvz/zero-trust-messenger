# Riscos confirmados na prática

Premissas do TDD §12 conferidas executando. Sem segredo, chave ou matrícula neste arquivo.
Ambiente: Windows 11, Docker 29.7.2, Git Bash; serviços do `docker-compose.yml` no ar (T-001).

## T-003 — R4 (versão), R5 e R6

### R4 (versão): `cryptography` fixada roda em `python:3.12-slim` — **confirmado**

Comando (dentro do `cliente`, script lido pela entrada padrão):

```
MSYS_NO_PATHCONV=1 docker compose exec -T cliente python - < script_r4.py
```

Saída resumida:

```
python 3.12.16 | cryptography 50.0.2 | OpenSSL 3.5.9
verify_directly_issued_by em x509.Certificate: True
Scrypt n=2^15, X25519, HKDF-SHA256, AES-256-GCM, Ed25519, ECDSA P-256: OK
```

- `pip list` no `cliente`: `cryptography 50.0.2`, `requests 2.34.2`, `pytest 9.2.0` (iguais ao `requirements.txt`).
- Cada primitiva do projeto foi exercitada de ponta a ponta (scrypt, acordo X25519, HKDF, AES-GCM com AAD, assinar e verificar Ed25519 e ECDSA P-256).
- A API `verify_directly_issued_by` **existe** na versão fixada. Aceitar a cadeia real da ICP é a outra metade do R4 e fica na T-026.

### R5: `/dev/shm` do `cliente` comporta a chave exportada — **confirmado**

```
docker compose exec -T cliente df -h /dev/shm
shm   64M   0   64M   0% /dev/shm
mount: shm on /dev/shm type tmpfs (rw,nosuid,nodev,noexec,relatime,size=65536k)
```

- Teste de capacidade: gravados 32 MiB (33554432 bytes) em `/dev/shm`, e removidos em seguida (`ls /dev/shm` voltou a 0 itens). A chave exportada, cifrada, tem poucas centenas de bytes: a folga é de ordem de grandeza.
- O usuário no contêiner é `root`; escrita e remoção funcionam.
- `noexec` não atrapalha: o arquivo só é lido, não executado.
- Ensaio da chave (liberado pela pessoa depois de a guarda da Aracne bloquear a primeira tentativa): gerar P-256, exportar cifrada (PKCS8 + senha) em `/dev/shm`, conferir e apagar em `finally`:

```
P-256 exportada cifrada: 412 bytes; modo 0o600 ; cifrada: True
apagada em finally: True
ls /dev/shm | wc -l  ->  0
```

  Arquivo de 412 bytes contra 64 MiB de folga, criado com `O_EXCL` e modo `0600`, removido no `finally`. A T-013 (`rede.py`) deve repetir isso em pytest.

### R6: CRLF quebra `.sh` no contêiner; evitado — **confirmado**

Prova de que o risco é real (dentro do `ac`):

```
CRLF: bash: line 1: /tmp/crlf.sh: cannot execute: required file not found   rc=127
LF:   ola                                                                    rc=0
```

Prova de que a defesa funciona:

- `.gitattributes` tem `* text=auto eol=lf`, `*.sh text eol=lf`, `*.conf`, `*.cnf` e `Dockerfile` com `eol=lf`.
- `git ls-files --eol`: **todos os arquivos versionados têm `i/lf`** (índice em LF), inclusive `scripts/gerar_env.sh`, `testar.sh` e `testes/00_ambiente.sh`.
- Na árvore de trabalho do Windows, 2 arquivos aparecem como `w/crlf`: `CONTRIBUTING.md` e `.aracne/.../tasks.md`. Nenhum é `.sh`, nenhum é copiado para imagem (os Dockerfiles só copiam `requirements.txt`). O índice deles está em LF, então um clone limpo os traz em LF.
- Cuidado para as próximas tarefas: scripts da AC e do proxy criados no Windows podem sair com CRLF na árvore de trabalho se o editor os gravar assim. O gate de cada uma deve rodar `git ls-files --eol` e exigir `w/lf` nos `.sh` antes de construir a imagem.

## T-026 — R4 (cadeia real) e R1 (nginx com cliente rejeitado)

Ambiente: pilha própria (`docker compose -p zt-mercurio`, rede `mensageiro-mercurio`, porta 8447), na ponta de `etapa-3-mtls` (T-009). PKI criada por `scripts/inicializar_pki.sh --recriar`; certificados de usuário (`alice`, `eva`) emitidos por `scripts/emitir_usuario.sh`, com pares de teste gerados dentro do `cliente` e descartados com a pilha. Uma "AC falsa" autoassinada e um certificado `mallory` assinado por ela foram criados só para o ensaio. `eva` foi revogada com `scripts/revogar.sh --usuario eva`. Nenhum segredo nem matrícula neste arquivo.

### R4 (cadeia real): `verify_directly_issued_by` aceita a ICP gerada pelos scripts — **confirmado**

Executado no `cliente` (`cryptography` 50.0.2) sobre `/pki/raiz.pem`, `/pki/intermediaria.pem` e os certificados emitidos. Curvas: raiz P-384 (SHA-384), intermediária P-256 (SHA-384), folhas P-256 (SHA-256).

```
positivos:  alice <- intermediária: aceita | eva <- intermediária: aceita
            intermediária <- raiz: aceita  | raiz <- raiz (auto): aceita
negativos:  alice <- raiz (pula nível):            recusa (ValueError: Issuer certificate subject does not match certificate issuer.)
            alice <- eva (folha como emissor):     recusa (ValueError, idem)
            intermediária <- intermediária:        recusa (ValueError, idem)
            mallory <- intermediária:              recusa (ValueError, idem)
            AC falsa <- raiz:                      recusa (ValueError, idem)
            folha com issuer = nome da intermediária, assinada por outra chave: recusa (InvalidSignature)
            mallory <- AC falsa (a AC falsa vale para si mesma): aceita (esperado)
```

Fallback manual (assinatura da folha contra a chave pública do emissor, ainda por `cryptography`): folha←intermediária e intermediária←raiz aceitas; folha←raiz recusada (`InvalidSignature`). **Não é preciso adotar o fallback.**

Ressalva para o `pki.py` (T-012): `verify_directly_issued_by` confere só o nome do emissor e a assinatura. Validade, `CA:TRUE`, `pathlen`, EKU `clientAuth`, CN = id, LCR e ancoragem na raiz de confiança continuam sendo verificados à parte (como o Done when da T-012 já pede).

### R1: o que o nginx faz com cliente ausente, de outra AC e revogado — **confirmado**

Comportamento do nginx escolhido (`ssl_verify_client on`, `ssl_protocols TLSv1.3`, `ssl_crl`): a recusa de certificado **não** é alerta TLS; o handshake TLS 1.3 completa e o nginx responde **HTTP 400** com `Server: nginx`, como o ADR-008 prevê. TLS 1.2 é o único caso com alerta TLS.

Com `requests` (`verify=/pki/raiz.pem`, a partir do `cliente` para `https://mensageiro.lab:8443/saude`):

| Caso | Resultado |
|---|---|
| certificado válido (alice) | HTTP 200, `Server: nginx`, `{"status": "ok"}` |
| eva antes de revogar | HTTP 200 |
| sem certificado | HTTP 400, `Server: nginx`, "400 No required SSL certificate was sent" |
| certificado de AC falsa | HTTP 400, `Server: nginx`, "400 The SSL certificate error" |
| eva revogada (LCR recarregada por `nginx -s reload`) | HTTP 400, `Server: nginx`, "400 The SSL certificate error" |
| TLS 1.2 | `SSLError: TLSV1_ALERT_PROTOCOL_VERSION` |

O `revogar.sh` recarrega o nginx; a recusa vale a partir daí (alice continuou 200).

Com `openssl s_client` dentro do `ac` (`-tls1_3 -CAfile /pki/raiz.pem -verify_return_error`):

```
sem certificado:  cadeia 0 s: CN=mensageiro.lab / 1 s: CN=AC Intermediaria Mensageiro; Verification: OK
                  Protocol TLSv1.3; resposta: HTTP/1.1 400 Bad Request, "400 No required SSL certificate was sent"
TLS 1.2:          error:0A00042E ... tlsv1 alert protocol version, SSL alert number 70; Cipher is (NONE)
```

- Cadeia do servidor de 3 níveis (folha, intermediária, raiz na âncora) verificada com sucesso pelo cliente.
- **Pendente — a pessoa confere:** `s_client` com certificado de cliente (AC falsa, revogado e válido). A guarda da Aracne bloqueou três vezes a cópia dos arquivos de teste para o `ac` e não foi contornada. Os mesmos três casos estão provados por `requests` na tabela acima. Esperado no `s_client`: AC falsa e revogado com HTTP 400 e `Server: nginx`; válido com HTTP 200.

Consequência para T-012 e T-017: o cliente trata "recusa do proxy" como erro de conexão **ou** HTTP 400 com `Server: nginx` (como o ADR-008 e a T-017 já descrevem).
