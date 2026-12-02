#!/usr/bin/env bash
# Emite um certificado a partir de um CSR lido do stdin; imprime o certificado PEM no stdout.
# Uso: emitir.sh <servidor|usuario> <id> [email]
#   servidor: <id> deve ser mensageiro.lab (CN do CSR = id); SAN DNS:mensageiro.lab; serverAuth; 90 dias.
#   usuario:  <id> no regex do ADR-009 (alice, bruno, eva); CN do CSR = id; SAN email:<id>@cerradosaude.lab;
#             clientAuth; 365 dias. O e-mail, se informado, deve ser exatamente <id>@cerradosaude.lab.
# Extensões, SAN, EKU e validade vêm do perfil e dos argumentos, nunca do CSR (copy_extensions = none).
# Recusas (código 3, mensagem em stderr), nesta ordem: (1) CSR legível; (2) assinatura do CSR válida;
# (3) chave pública EC P-256; (4) CN igual ao id e dentro do regex; (5) CSR sem extensões (nem CA:TRUE).
# Só usa a chave da intermediária; a chave da raiz não é tocada aqui (AC-002.6).
source "$(dirname "${BASH_SOURCE[0]}")/_comum.sh"

DOMINIO_EMAIL="cerradosaude.lab"
SERVIDOR_ID="mensageiro.lab"
REGEX_ID='^[a-z][a-z0-9_-]{1,31}$'

uso() { echo "uso: emitir.sh <servidor|usuario> <id> [email]  (CSR no stdin; certificado PEM no stdout)" >&2; exit 1; }
recusar() { echo "recusado: $*" >&2; exit 3; }

[ $# -ge 2 ] && [ $# -le 3 ] || uso
TIPO="$1"; ID="$2"; EMAIL="${3:-}"
exigir_senha SENHA_INTERMEDIARIA

I="$PKI_DIR/inter"
[ -s "$I/inter.crt" ] && [ -s "$I/inter.key" ] || { echo "erro: a AC Intermediária ainda não existe; rode criar_intermediaria.sh." >&2; exit 1; }

# Perfil, validade e SAN a partir do tipo e do id (não do CSR).
case "$TIPO" in
    servidor)
        [ "$ID" = "$SERVIDOR_ID" ] || recusar "o id do servidor deve ser $SERVIDOR_ID (recebido: $ID)"
        [ -z "$EMAIL" ] || recusar "certificado de servidor não leva e-mail"
        PERFIL=v3_servidor; DIAS=90; SAN="DNS:$SERVIDOR_ID" ;;
    usuario)
        [[ "$ID" =~ $REGEX_ID ]] || recusar "id de usuário '$ID' fora do padrão $REGEX_ID"
        [ -n "$EMAIL" ] || EMAIL="$ID@$DOMINIO_EMAIL"
        [ "$EMAIL" = "$ID@$DOMINIO_EMAIL" ] || recusar "o e-mail deve ser $ID@$DOMINIO_EMAIL (recebido: $EMAIL)"
        PERFIL=v3_cliente; DIAS=365; SAN="email:$EMAIL" ;;
    *) uso ;;
esac
export SAN_EXT="$SAN"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/req.csr"

# (1) CSR legível.
[ -s "$TMP/req.csr" ] || recusar "CSR vazio"
openssl req -in "$TMP/req.csr" -noout -text > "$TMP/req.txt" 2>/dev/null \
    || recusar "CSR ilegível (não é um PEM de CSR válido)"

# (2) Assinatura do CSR válida (prova de posse da chave).
# (o "openssl req -verify" devolve código 0 mesmo quando a assinatura falha: o resultado está no texto)
VERIFICACAO="$(openssl req -in "$TMP/req.csr" -verify -noout 2>&1 || true)"
echo "$VERIFICACAO" | grep -q "verify OK" \
    || recusar "assinatura do CSR inválida (falha a prova de posse da chave)"

# (3) Chave pública EC P-256.
grep -q "Public Key Algorithm: id-ecPublicKey" "$TMP/req.txt" && grep -q "ASN1 OID: prime256v1" "$TMP/req.txt" \
    || recusar "a chave pública do CSR deve ser EC P-256 (prime256v1)"

# (4) CN do CSR igual ao id (e o id já passou pelo regex acima).
CN="$(openssl req -in "$TMP/req.csr" -noout -subject -nameopt multiline 2>/dev/null | sed -n 's/^ *commonName *= *//p' | head -1)"
[ "$CN" = "$ID" ] || recusar "o CN do CSR ('$CN') não é igual ao id '$ID'"

# (5) CSR sem extensões: nada de CA:TRUE nem de qualquer outro pedido de extensão.
# O openssl imprime o rótulo "Requested Extensions:" mesmo vazio; só conta o que vem depois dele.
EXTENSOES="$(awk '/Requested Extensions:/{f=1; next} /Signature Algorithm:/{f=0} f' "$TMP/req.txt" | grep -v '^[[:space:]]*$' || true)"
if [ -n "$EXTENSOES" ]; then
    if echo "$EXTENSOES" | grep -q "CA:TRUE"; then
        recusar "o CSR pede CA:TRUE; uma AC não emite certificado de CA a partir deste fluxo"
    fi
    recusar "o CSR traz extensões (as extensões vêm do perfil da AC, nunca do CSR)"
fi

# Emissão pela intermediária. A cópia por número de série fica em $I/emitidos/<SERIAL>.pem e o
# registro em $I/index.txt (openssl ca).
umask 077
openssl ca -batch -notext -config "$CNF_DIR/intermediaria.cnf" -extensions "$PERFIL" \
    -days "$DIAS" -passin env:SENHA_INTERMEDIARIA \
    -in "$TMP/req.csr" -out "$TMP/cert.pem" > "$TMP/ca.log" 2>&1 \
    || { cat "$TMP/ca.log" >&2; echo "erro: a emissão pela intermediária falhou." >&2; exit 1; }

# Confere a cadeia antes de entregar.
CAFILE="$PKI_PUBLICO/raiz.pem"
[ -s "$CAFILE" ] || CAFILE="$PKI_DIR/raiz/raiz.crt"
INTERFILE="$PKI_PUBLICO/intermediaria.pem"
[ -s "$INTERFILE" ] || INTERFILE="$I/inter.crt"
openssl verify -CAfile "$CAFILE" -untrusted "$INTERFILE" "$TMP/cert.pem" > /dev/null 2>&1 \
    || { echo "erro: o certificado emitido não fecha a cadeia até a raiz." >&2; exit 1; }

SERIAL="$(openssl x509 -in "$TMP/cert.pem" -noout -serial | cut -d= -f2)"
echo "emitido: $TIPO $ID, serial $SERIAL, $DIAS dias, SAN $SAN" >&2
cat "$TMP/cert.pem"
