# Roteiro de gravação (simples)

Siga na ordem. Um passo por vez: **Faça**, **Diga**, **Espere ver**. Se um passo não mostrar o que se espera, pare e
recomece a gravação do passo 0. O que não aparece no vídeo não conta. Detalhes e explicações: `docs/guia-video.md`.

0. **Antes de gravar** (nesta ordem):
   - abra o Docker Desktop e espere ele ficar pronto;
   - abra o **Git Bash** (não o PowerShell nem o CMD) na pasta `C:\Users\ACT\Documents\Personal\Criptorafia - Projeto Final`:
     botão direito na pasta → "Open Git Bash here", ou digite `cd "/c/Users/ACT/Documents/Personal/Criptorafia - Projeto Final"`;
   - nessa janela, rode `docker compose down -v`; depois `docker ps --format '{{.Names}} {{.Ports}}' | grep 8443`
     não pode mostrar nada;
   - confirme que o `.env` do projeto já tem a sua matrícula (não abra o arquivo na gravação);
   - aumente a fonte do terminal até ler de longe.

1. **Faça:** nesta mesma janela, **antes de começar a gravar**, cole e rode (digite uma senha qualquer, escolhida agora, a mesma para os três usuários; ela não aparece na tela; as senhas da AC e do proxy já estão no `.env`):
```bash
source scripts/preparar_terminal.sh
```
**Diga:** (nada ainda; este passo é de preparo, fora da gravação).
**Espere ver:** `Terminal pronto: senha definida, cli disponível, caminhos sem conversão.`

**Comece a gravar agora, no Bloco 1. Use a mesma janela até o fim; se abrir outra, repita o passo 1.**

### Bloco 1 — Apresentação

2. **Faça:** cole e rode:
```bash
ls
```
**Diga:** meu nome, minha matrícula, e este é o projeto Mensageiro Seguro.
**Espere ver:** `README.md`, `docker-compose.yml`, `ac`, `cliente`, `proxy`, `servidor`.

3. **Faça:** cole e rode (role a tela até o fim do arquivo):
```bash
cat docker-compose.yml
```
**Diga:** quatro serviços: `ac`, `proxy`, `servidor` e `cliente`; só o `proxy` publica porta, a 8443.
**Espere ver:** `ports` só no `proxy` e `expose` no `servidor`.

### Bloco 2 — Subida

4. **Faça:** cole e rode (a espera pode ser cortada na edição):
```bash
docker compose up -d --build
```
**Diga:** subo tudo do zero, com build.
**Espere ver:** quatro linhas `Container ... Started`.

5. **Faça:** cole e rode:
```bash
docker compose ps
```
**Diga:** os quatro serviços no ar; só a 8443 do `proxy` está aberta para fora.
**Espere ver:** quatro serviços `Up` e `0.0.0.0:8443->8443/tcp` só no `proxy`.

### Bloco 3 — AC

6. **Faça:** cole e rode:
```bash
scripts/inicializar_pki.sh
```
**Diga:** crio a AC raiz, a intermediária e o certificado do servidor.
**Espere ver:** `PKI pronta` e `fullchain.pem entregue ao proxy`.

7. **Faça:** cole e rode:
```bash
docker compose exec -T ac openssl x509 -in /pki/raiz.pem -noout -subject -dates -ext basicConstraints,keyUsage
```
**Diga:** a raiz é autoassinada, vale 10 anos e só serve para assinar certificados e a LCR.
**Espere ver:** `CN = AC Raiz Mensageiro` com a matrícula, `CA:TRUE` e `Certificate Sign, CRL Sign`.

8. **Faça:** cole e rode:
```bash
docker compose exec -T ac openssl x509 -in /pki/intermediaria.pem -noout -subject -issuer -ext basicConstraints
```
**Diga:** a intermediária foi emitida pela raiz e não pode criar outras ACs.
**Espere ver:** `CA:TRUE, pathlen:0` e o emissor `AC Raiz Mensageiro`.

9. **Faça:** cole e rode:
```bash
docker compose exec -T ac sh -c 'head -1 /ac/dados/raiz/*.key /ac/dados/inter/*.key'
```
**Diga:** as chaves da AC ficam em disco cifradas com senha.
**Espere ver:** `BEGIN ENCRYPTED PRIVATE KEY` duas vezes.

### Bloco 4 — HTTPS e mTLS

10. **Faça:** cole e rode tudo de uma vez (o certificado de `alice` aqui é temporário, só para esta prova):
```bash
docker compose exec -T ac sh <<'EOF' 2>&1 | tr -d '\r'
REQ='GET /saude HTTP/1.1\r\nHost: mensageiro.lab\r\nConnection: close\r\n\r\n'
SC="openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab -CAfile /pki/raiz.pem"
echo "== 1) sem certificado de cliente"
(printf "$REQ"; sleep 2) | $SC -tls1_3 -quiet -ign_eof 2>&1 | grep -E "^depth=|HTTP/1.1|400 No required"
echo "== 2) versao do TLS e cadeia"
printf '' | $SC 2>&1 | grep -E "^ *[0-9] s:|New, |Verification"
echo "== 3) TLS 1.2"
printf '' | $SC -tls1_2 2>&1 | grep -E "alert protocol version|New, "
d=$(mktemp -d)
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout $d/u.key -out $d/u.csr -subj "/C=BR/O=Rede Cerrado Saude/CN=alice" 2>/dev/null
/ac/scripts/emitir.sh usuario alice < $d/u.csr > $d/u.crt 2>/dev/null
echo "== 4) com certificado de cliente"
(printf "$REQ"; sleep 2) | $SC -tls1_3 -cert $d/u.crt -key $d/u.key -quiet -ign_eof 2>&1 | grep -E "HTTP/1.1|status"
rm -rf $d
EOF
```
**Diga:** sem certificado o proxy responde 400; só TLS 1.3 funciona; com certificado de cliente, 200.
**Espere ver:** `HTTP/1.1 400`, `TLSv1.3`, `Verification: OK`, `New, (NONE)` no TLS 1.2 e `HTTP/1.1 200 OK`.

### Bloco 5 — Registro

11. **Faça:** cole e rode (cria chaves, pede o certificado à AC e publica o pacote de cada um):
```bash
for u in alice bruno eva; do scripts/registrar_usuario.sh $u; done
```
**Diga:** cada usuário gera as próprias chaves no cliente; só o CSR vai à AC.
**Espere ver:** `pacote publicado: alice`, `bruno` e `eva`.

12. **Faça:** cole e rode:
```bash
docker compose exec -T cliente ls -l /dados/alice
```
**Diga:** as chaves privadas estão num único arquivo, `chaves.enc`, só com acesso do dono.
**Espere ver:** `chaves.enc` com `-rw-------`.

13. **Faça:** cole e rode:
```bash
docker compose exec -T cliente sh -c 'head -c 48 /dados/alice/chaves.enc | od -An -tx1; grep -c PRIVATE /dados/alice/chaves.enc; true'
```
**Diga:** o arquivo é cifrado com senha (scrypt e AES-GCM): não tem nada legível.
**Espere ver:** bytes em hexa sem sentido e `0` na contagem de `PRIVATE`.

14. **Faça:** cole e rode:
```bash
cli diretorio --como alice
```
**Diga:** o servidor lista quem publicou o pacote de chaves públicas.
**Espere ver:** `alice`, `bruno` e `eva`.

15. **Faça:** cole e rode:
```bash
docker compose exec -T cliente cat /dados/alice/certificado.pem | docker compose exec -T ac openssl x509 -noout -text | grep -E "Issuer:|Subject:|CA:|TLS Web|email:|Not After"
```
**Diga:** este é o certificado de usuário da Alice: nome no CN, e-mail no SAN e só uso de cliente.
**Espere ver:** `CN = alice`, `CA:FALSE`, `TLS Web Client Authentication` e `email:alice@cerradosaude.lab`.

### Bloco 6 — Mensagens

16. **Faça:** cole e rode:
```bash
cli enviar alice bruno "Oi Bruno, reuniao as 15h na sala azul"
```
**Diga:** Alice cifra e assina a mensagem para o Bruno e envia.
**Espere ver:** `mensagem enviada: alice -> bruno`.

17. **Faça:** cole e rode:
```bash
docker compose exec -T cliente sh -c 'cat /simulacao/servidor/caixas/bruno/*.json | cut -c1-400'
```
**Diga:** o servidor guarda o envelope: o cabeçalho aparece em claro (metadados), o texto não.
**Espere ver:** `"de": "alice"`, `"para": "bruno"` e `cifrado` em Base64 ilegível.

18. **Faça:** cole e rode:
```bash
docker compose exec -T cliente grep -rlF "reuniao" /simulacao/servidor ; echo "código do grep: $?"
```
**Diga:** procuro o texto da mensagem em todo o servidor e não acho.
**Espere ver:** `código do grep: 1` (código 1 = texto não encontrado, é o resultado esperado).

19. **Faça:** cole e rode:
```bash
cli receber bruno
```
**Diga:** Bruno verifica a assinatura, decifra e lê.
**Espere ver:** `alice: Oi Bruno, reuniao as 15h na sala azul` e `1 aceita(s), 0 descartada(s)`.

20. **Faça:** cole e rode:
```bash
cli enviar bruno alice "Combinado, Alice. Levo os relatorios"
```
**Diga:** Bruno responde para a Alice.
**Espere ver:** `mensagem enviada: bruno -> alice`.

21. **Faça:** cole e rode:
```bash
cli receber alice
```
**Diga:** Alice lê a resposta.
**Espere ver:** `bruno: Combinado, Alice. Levo os relatorios`.

### Bloco 7 — Ataques (a Eva é a atacante)

22. **Faça:** cole e rode:
```bash
cli atacar sem-certificado
```
**Diga:** sem certificado de cliente, o proxy recusa (mTLS).
**Espere ver:** `BLOQUEADO` e `HTTP 400`.

23. **Faça:** cole e rode:
```bash
cli atacar ac-falsa
```
**Diga:** certificado de uma AC falsa: o proxy só confia na AC do projeto.
**Espere ver:** `BLOQUEADO`.

24. **Faça:** cole e rode:
```bash
cli atacar publicar-como-bruno
```
**Diga:** o servidor exige que o nome no certificado seja o dono do pacote.
**Espere ver:** `BLOQUEADO` e `id_diferente_do_cn`.

25. **Faça:** cole e rode:
```bash
cli atacar ler-servidor
```
**Diga:** com acesso ao servidor, Eva não acha o texto: a mensagem é cifrada de ponta a ponta.
**Espere ver:** `BLOQUEADO`.

26. **Faça:** cole e rode:
```bash
cli atacar adulterar
```
**Diga:** mudar um bit do envelope quebra a assinatura e a autenticação do AES-GCM.
**Espere ver:** `BLOQUEADO` e `assinatura inválida`.

27. **Faça:** cole e rode:
```bash
cli atacar redirecionar
```
**Diga:** trocar o destinatário é barrado pela verificação do destinatário, pela assinatura e pelo AAD.
**Espere ver:** `BLOQUEADO` e `destinatário não confere`.

28. **Faça:** cole e rode:
```bash
cli atacar repetir
```
**Diga:** reenviar uma mensagem já entregue é recusado: o id dela já foi visto.
**Espere ver:** `BLOQUEADO` e `repetida`.

29. **Faça:** cole e rode:
```bash
cli atacar falsificar
```
**Diga:** a Eva não consegue se passar pela Alice: o servidor confere o certificado e o cliente confere a assinatura.
**Espere ver:** `BLOQUEADO` e `remetente_diferente_do_cn`.

30. **Faça:** cole e rode:
```bash
cli atacar trocar-chave
```
**Diga:** se a chave do Bruno mudar no servidor, a Alice é avisada e o envio para.
**Espere ver:** `BLOQUEADO` e `chave alterada`.

### Bloco 8 — Revogação

31. **Faça:** cole e rode:
```bash
scripts/revogar.sh --usuario eva
```
**Diga:** revogo o certificado da Eva pelo número de série e o proxy recarrega a lista de revogação.
**Espere ver:** `proxy recarregado com a nova LCR`.

32. **Faça:** cole e rode:
```bash
cli atacar revogado
```
**Diga:** a Eva tenta conectar de novo e o proxy recusa o certificado revogado.
**Espere ver:** `BLOQUEADO` e `HTTP 400`.

### Bloco 9 — Testes

33. **Faça:** cole e rode (leva uns 8 minutos; a espera pode ser cortada na edição, mas deixe o final inteiro):
```bash
./testar.sh
```
**Diga:** o script recria a AC, registra os três usuários, troca mensagens e roda os 10 ataques.
**Espere ver:** `93/93 testes aprovados`.

### Bloco 10 — Código

34. **Faça:** cole e rode:
```bash
sed -n '/^def info_hkdf/,/^# --- recebimento/p' cliente/cripto.py
```
**Diga:** envio: chave efêmera nova, HKDF com remetente e destinatário, AES-GCM com o cabeçalho como AAD e assinatura.
**Espere ver:** `def montar_envelope` com `AESGCM`, `info_hkdf` e a assinatura Ed25519.

35. **Faça:** cole e rode:
```bash
sed -n '/^def abrir_envelope/,$p' cliente/cripto.py
```
**Diga:** recebimento: destinatário, pacote do remetente, assinatura antes de decifrar, janela de tempo, repetição e só então a decifragem.
**Espere ver:** `def abrir_envelope` com as verificações em ordem.

Ao terminar: pare a gravação.
Publique o vídeo no YouTube como **não listado**, no Google Drive ou no OneDrive, com permissão de visualização para quem tiver o link.
Cole o link aqui: `______________________________`

## Se der erro

- Erro com `C:/Program Files/Git/...` no caminho: rode o passo 1 de novo, nesta janela.
- `cli: command not found`: rode o passo 1 de novo, nesta janela.
- Porta 8443 ocupada: rode `docker compose down -v` na pasta do projeto e repita o passo 4.
