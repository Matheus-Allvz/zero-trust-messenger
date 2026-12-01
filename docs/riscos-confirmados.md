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
