#!/usr/bin/env bash
# Grupo "Transporte" (Etapa 3, REQ-005 e REQ-006): TLS 1.3, mTLS, LCR e cabeçalhos de identidade no proxy.
# Carregado por testar.sh; cada função AC_* é um teste (código 0 = OK).
# Pré-condição: `docker compose up -d` com o arquivo de variáveis gerado e a PKI inicializada
# (scripts/inicializar_pki.sh); o teste cria a PKI e o certificado do servidor se faltarem.
# Os clientes de teste são `openssl s_client` rodando DENTRO do serviço ac (que está na rede mensageiro
# e resolve mensageiro.lab), com certificados de teste que o próprio teste emite e apaga.
GRUPO_ARQUIVO="Transporte"

# Funções de apoio executadas dentro do contêiner ac (texto enviado ao bash -s junto com a chamada).
_PRX_LIB='
d=$(mktemp -d); trap "rm -rf $d" EXIT
# Certificado de usuário emitido pela AC do projeto: $d/<id>.crt e $d/<id>.key
mk() {
  openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout "$d/$1.key" -out "$d/$1.csr" \
      -subj "/C=BR/O=Rede Cerrado Saude/CN=$1" 2>/dev/null
  /ac/scripts/emitir.sh usuario "$1" < "$d/$1.csr" > "$d/$1.crt" 2>/dev/null
}
# AC falsa e um certificado "alice" assinado por ela: $d/falsa.crt e $d/falsa.key
mk_falsa() {
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout "$d/fca.key" -out "$d/fca.crt" \
      -subj "/CN=AC Falsa" -days 2 2>/dev/null
  openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout "$d/falsa.key" -out "$d/falsa.csr" \
      -subj "/C=BR/O=Rede Cerrado Saude/CN=alice" 2>/dev/null
  printf "extendedKeyUsage=clientAuth\n" > "$d/ext"
  openssl x509 -req -in "$d/falsa.csr" -CA "$d/fca.crt" -CAkey "$d/fca.key" -CAcreateserial -out "$d/falsa.crt" \
      -days 2 -extfile "$d/ext" 2>/dev/null
}
# req <crt|-> <key|-> <requisição HTTP em formato printf>: devolve a resposta (ou o erro de TLS).
req() {
  local opc="" ; [ "$1" != "-" ] && opc="-cert $1 -key $2"
  (printf "$3"; sleep 2) | openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab \
      -tls1_3 -CAfile /pki/raiz.pem $opc -quiet -ign_eof 2>&1
}
GET="GET /saude HTTP/1.1\r\nHost: mensageiro.lab\r\nConnection: close\r\n\r\n"
'

# Roda um trecho dentro do ac, com a biblioteca acima; argumentos viram $1, $2...
_prx() {
    local trecho="$1"; shift
    printf '%s\n%s\n' "$_PRX_LIB" "$trecho" | MSYS_NO_PATHCONV=1 docker compose exec -T ac bash -s -- "$@" 2>&1 | tr -d '\r'
}

# Garante PKI pronta e o nginx do proxy no ar com o certificado do servidor; senão tenta inicializar.
_proxy_pronto() {
    if _prx 'req - - "$GET"' | grep -qE "HTTP/1\.[01] [0-9]{3}"; then return 0; fi
    scripts/inicializar_pki.sh >/dev/null 2>&1
    local i
    for i in 1 2 3 4 5 6 7 8; do
        _prx 'req - - "$GET"' | grep -qE "HTTP/1\.[01] [0-9]{3}" && return 0
        sleep 2
    done
    echo "o proxy não responde em mensageiro.lab:8443 (nginx não iniciou? veja docker compose logs proxy)"
    return 1
}

AC_005_1_proxy_escuta_8443_com_certificado_do_servidor_e_cadeia_da_intermediaria() {
    _proxy_pronto || return 1
    local s
    s="$(_prx 'printf "" | openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab -tls1_3 -CAfile /pki/raiz.pem -verify_hostname mensageiro.lab -showcerts 2>&1')"
    echo "$s" | grep -q "Verify return code: 0 (ok)" || { echo "certificado do servidor não verifica contra a raiz: $(echo "$s" | grep -E 'Verify return|verify error' | head -2)"; return 1; }
    echo "$s" | grep -q "CN = mensageiro.lab" || { echo "o certificado apresentado não é o de mensageiro.lab"; return 1; }
    echo "$s" | grep -q "CN = AC Intermediaria Mensageiro" || { echo "a intermediária não vem na cadeia apresentada"; return 1; }
}

AC_005_2_s_client_mostra_tls_1_3() {
    _proxy_pronto || return 1
    local s
    s="$(_prx 'printf "" | openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab -CAfile /pki/raiz.pem 2>&1')"
    echo "$s" | grep -qE "Protocol *: TLSv1\.3|New, TLSv1\.3" || { echo "s_client não mostra TLS 1.3: $(echo "$s" | grep -E 'Protocol|New,' | head -2)"; return 1; }
}

AC_005_3_s_client_mostra_cadeia_de_tres_niveis() {
    _proxy_pronto || return 1
    local s
    s="$(_prx 'printf "" | openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab -CAfile /pki/raiz.pem -verify_return_error 2>&1')"
    # O proxy envia servidor + intermediária (níveis 0 e 1); a raiz é o terceiro nível, confiada em /pki/raiz.pem.
    echo "$s" | grep -qE "^ *0 s:.*CN *= *mensageiro\.lab" || { echo "cadeia sem o certificado do servidor no nível 0"; return 1; }
    echo "$s" | grep -qE "^ *1 s:.*CN *= *AC Intermediaria Mensageiro" || { echo "cadeia sem a intermediária no nível 1"; return 1; }
    # O emissor (i:) vem na linha seguinte à do assunto (s:).
    echo "$s" | grep -A1 -E "^ *1 s:" | grep -qE "i:.*CN *= *AC Raiz Mensageiro" || { echo "a intermediária não é emitida pela raiz (terceiro nível)"; return 1; }
    echo "$s" | grep -q "Verify return code: 0 (ok)" || { echo "a cadeia de três níveis não verifica contra a raiz"; return 1; }
}

AC_005_4_tls_inferior_a_1_3_e_recusado() {
    _proxy_pronto || return 1
    local v s
    for v in tls1_2 tls1_1; do
        s="$(_prx "printf '' | openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab -$v -CAfile /pki/raiz.pem 2>&1")"
        # Recusado = sem cifra negociada ("Cipher is (NONE)") ou alerta de versão. Se negociasse, haveria uma cifra TLS 1.2.
        if ! echo "$s" | grep -qE "Cipher is \(NONE\)|alert protocol version|no protocols available|unsupported protocol"; then
            echo "o proxy parece ter aceitado -$v: $(echo "$s" | grep -E 'Protocol|Cipher|New,' | head -2 | tr '\n' ' ')"
            return 1
        fi
    done
}

AC_005_5_requisicao_sem_certificado_de_cliente_e_recusada() {
    _proxy_pronto || return 1
    local s
    s="$(_prx 'req - - "$GET"')"
    echo "$s" | grep -qE "HTTP/1\.[01] 200" && { echo "o proxy atendeu sem certificado de cliente: $s"; return 1; }
    echo "$s" | grep -qiE "HTTP/1\.[01] 400|alert|error|certificate required|handshake" || { echo "esperava HTTP 400, alerta TLS ou queda; recebi: ${s:-nada}"; return 1; }
}

AC_005_6_requisicao_com_certificado_de_outra_ac_e_recusada() {
    _proxy_pronto || return 1
    local s
    s="$(_prx 'mk_falsa; req "$d/falsa.crt" "$d/falsa.key" "$GET"')"
    echo "$s" | grep -qE "HTTP/1\.[01] 200" && { echo "o proxy aceitou certificado de AC falsa: $s"; return 1; }
    echo "$s" | grep -qiE "HTTP/1\.[01] 400|alert|error|unknown ca|handshake" || { echo "esperava recusa; recebi: ${s:-nada}"; return 1; }
}

AC_005_7_requisicao_com_certificado_de_alice_e_aceita() {
    _proxy_pronto || return 1
    local s
    s="$(_prx 'mk alice; req "$d/alice.crt" "$d/alice.key" "$GET"')"
    echo "$s" | grep -qE "HTTP/1\.[01] 200" || { echo "o proxy não aceitou o certificado de alice: ${s:-nada}"; return 1; }
    echo "$s" | grep -q '"status"' || { echo "resposta do servidor sem corpo esperado: $s"; return 1; }
}

AC_005_8_certificado_revogado_e_recusado_apos_o_reload() {
    _proxy_pronto || return 1
    local serial antes depois
    # Emite o certificado, prova que é aceito, revoga pelo serial (o script recarrega o nginx) e prova a recusa.
    # O certificado fica num arquivo do ac entre as chamadas, porque cada _prx tem a sua pasta temporária.
    serial="$(_prx 'mk eva; cp "$d/eva.crt" /tmp/teste_eva.crt; cp "$d/eva.key" /tmp/teste_eva.key; openssl x509 -in "$d/eva.crt" -noout -serial | cut -d= -f2')"
    serial="$(echo "$serial" | tail -1 | tr -d '\r ')"
    [ -n "$serial" ] || { echo "falha ao emitir o certificado de teste"; return 1; }
    antes="$(_prx 'req /tmp/teste_eva.crt /tmp/teste_eva.key "$GET"')"
    echo "$antes" | grep -qE "HTTP/1\.[01] 200" || { echo "o certificado de eva deveria ser aceito antes da revogação: $antes"; _prx 'rm -f /tmp/teste_eva.*' >/dev/null; return 1; }
    scripts/revogar.sh "$serial" >/dev/null 2>&1 || { echo "scripts/revogar.sh falhou"; _prx 'rm -f /tmp/teste_eva.*' >/dev/null; return 1; }
    depois="$(_prx 'req /tmp/teste_eva.crt /tmp/teste_eva.key "$GET"')"
    _prx 'rm -f /tmp/teste_eva.*' >/dev/null
    echo "$depois" | grep -qE "HTTP/1\.[01] 200" && { echo "o proxy ainda aceita o certificado revogado: $depois"; return 1; }
    echo "$depois" | grep -qiE "HTTP/1\.[01] 400|alert|revoked|error|handshake" || { echo "esperava recusa depois da revogação; recebi: ${depois:-nada}"; return 1; }
}

AC_006_1_proxy_repassa_veredito_dn_e_serial_e_nao_aceita_cabecalhos_forjados() {
    _proxy_pronto || return 1
    local cfg s
    # (a) a configuração efetiva do proxy define os cinco cabeçalhos.
    cfg="$(MSYS_NO_PATHCONV=1 docker compose exec -T proxy nginx -T 2>/dev/null | tr -d '\r')"
    for h in X-Proxy-Token X-Cliente-Verify X-Cliente-DN X-Cliente-Serial X-Cliente-CN; do
        echo "$cfg" | grep -q "proxy_set_header *$h" || { echo "a configuração do proxy não define $h"; return 1; }
    done
    # (b) cabeçalhos forjados pelo cliente não vencem: com o certificado de alice, a identidade é alice.
    s="$(_prx 'mk alice; req "$d/alice.crt" "$d/alice.key" "GET /saude HTTP/1.1\r\nHost: mensageiro.lab\r\nX-Cliente-CN: bruno\r\nX-Cliente-Verify: SUCCESS\r\nX-Proxy-Token: forjado\r\nConnection: close\r\n\r\n"')"
    echo "$s" | grep -qE "HTTP/1\.[01] 200" || { echo "com o certificado de alice e cabeçalhos forjados esperava 200 (os valores do nginx vencem): $s"; return 1; }
    # O servidor só aceita publicar pacote do próprio CN: se o X-Cliente-CN forjado (bruno) valesse, passaria.
    s="$(_prx 'mk alice; req "$d/alice.crt" "$d/alice.key" "PUT /pacotes/bruno HTTP/1.1\r\nHost: mensageiro.lab\r\nX-Cliente-CN: bruno\r\nContent-Type: application/json\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}"')"
    echo "$s" | grep -q "id_diferente_do_cn" || { echo "o CN forjado (bruno) não deveria valer; resposta: $s"; return 1; }
}

# ---------------------------------------------------------------------------------------------
# Primeira subida (correção da corrida: chave do servidor diferente do fullchain no proxy).

# Hash da chave pública do certificado que o proxy está servindo agora (vazio se não responde).
_pub_servida() {
    _prx 'printf "" | openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab -CAfile /pki/raiz.pem 2>/dev/null | openssl x509 -noout -pubkey 2>/dev/null | sha256sum | cut -c1-16' | tail -1 | tr -d '\r '
}
# Hash da chave pública da chave privada do proxy (dentro do contêiner dele).
_pub_da_chave() {
    MSYS_NO_PATHCONV=1 docker compose exec -T proxy sh -c 'openssl pkey -in /proxy/dados/servidor.key -passin env:SENHA_CHAVE_SERVIDOR -pubout 2>/dev/null | sha256sum | cut -c1-16' | tr -d '\r '
}
# Número de série do certificado que o proxy está servindo.
_serial_servido() {
    _prx 'printf "" | openssl s_client -connect mensageiro.lab:8443 -servername mensageiro.lab -CAfile /pki/raiz.pem 2>/dev/null | openssl x509 -noout -serial 2>/dev/null' | tail -1 | tr -d '\r '
}
# Espera o proxy servir TLS (até 40 s).
_espera_tls() {
    local i
    for i in $(seq 1 20); do
        [ -n "$(_serial_servido)" ] && return 0
        sleep 2
    done
    return 1
}

AC_015_1_proxy_descarta_fullchain_de_outra_chave_e_pede_nova_emissao() {
    _proxy_pronto || return 1
    local pub_chave pub_csr log_proxy
    # Planta um fullchain que NÃO é da chave do proxy (certificado autoassinado de outra chave) e reinicia.
    MSYS_NO_PATHCONV=1 docker compose exec -T proxy sh -c '
        openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout /tmp/outra.k -out /tmp/outra.crt -subj "/CN=mensageiro.lab" -days 2 2>/dev/null
        cp /tmp/outra.crt /proxy/dados/fullchain.pem; rm -f /tmp/outra.k /tmp/outra.crt' || { echo "não consegui plantar o fullchain de teste"; return 1; }
    docker compose restart proxy >/dev/null 2>&1 || { echo "falha ao reiniciar o proxy"; return 1; }
    sleep 6
    docker compose ps --format '{{.Service}} {{.State}}' | grep -q "^proxy running" || { echo "o proxy não ficou em execução com o fullchain trocado (devia esperar, não sair)"; return 1; }
    if MSYS_NO_PATHCONV=1 docker compose exec -T proxy test -s /proxy/dados/fullchain.pem 2>/dev/null; then
        echo "o proxy manteve um fullchain de outra chave"; return 1
    fi
    [ -z "$(_serial_servido)" ] || { echo "o nginx subiu com um fullchain de outra chave"; return 1; }
    log_proxy="$(docker compose logs proxy 2>&1 | tail -15)"
    echo "$log_proxy" | grep -q "não corresponde à chave" || { echo "o proxy não avisou que descartou o fullchain: $(echo "$log_proxy" | tail -3)"; return 1; }
    # O CSR que ficou no volume é o da chave atual (pronto para nova emissão).
    pub_chave="$(_pub_da_chave)"
    pub_csr="$(MSYS_NO_PATHCONV=1 docker compose exec -T proxy sh -c 'openssl req -in /proxy/dados/servidor.csr -noout -pubkey | sha256sum | cut -c1-16' | tr -d '\r ')"
    [ -n "$pub_chave" ] && [ "$pub_chave" = "$pub_csr" ] || { echo "o CSR do volume não é da chave atual do proxy"; return 1; }
    # Nova emissão: o nginx sobe, servindo um certificado da chave do proxy.
    ESPERA_CSR=20 scripts/emitir_servidor.sh >/dev/null 2>&1 || { echo "scripts/emitir_servidor.sh falhou depois do descarte"; return 1; }
    _espera_tls || { echo "o proxy não subiu depois da nova emissão"; return 1; }
    [ "$(_pub_servida)" = "$pub_chave" ] || { echo "o certificado servido não é da chave do proxy"; return 1; }
}

AC_015_1_primeira_subida_do_proxy_serve_tls_com_o_certificado_novo() {
    _proxy_pronto || return 1
    local antes depois pub_chave i
    antes="$(_serial_servido)"
    # Primeira subida de verdade do proxy: contêiner removido, volume dele esvaziado, subindo de novo ao
    # mesmo tempo em que a orquestração da PKI roda (a janela em que a corrida acontecia).
    docker compose rm -sf proxy >/dev/null 2>&1 || { echo "não consegui remover o proxy"; return 1; }
    MSYS_NO_PATHCONV=1 docker compose run --rm --no-deps --entrypoint sh proxy -c 'find /proxy/dados -mindepth 1 -delete' >/dev/null 2>&1 \
        || { echo "não consegui esvaziar o volume do proxy"; return 1; }
    docker compose up -d proxy >/dev/null 2>&1 || { echo "o proxy não subiu"; return 1; }
    scripts/inicializar_pki.sh >/dev/null 2>&1 || { echo "scripts/inicializar_pki.sh falhou na primeira subida"; return 1; }
    _espera_tls || { echo "o proxy não serve TLS depois da primeira subida: $(docker compose logs proxy 2>&1 | tail -3)"; return 1; }
    depois="$(_serial_servido)"
    pub_chave="$(_pub_da_chave)"
    [ -n "$depois" ] && [ "$depois" != "$antes" ] || { echo "o certificado servido não é novo (antes=$antes depois=$depois)"; return 1; }
    [ "$(_pub_servida)" = "$pub_chave" ] || { echo "o certificado servido não é da chave do proxy (key mismatch)"; return 1; }
    docker compose logs proxy 2>&1 | grep -qi "mismatch" && { echo "o log do proxy tem 'mismatch'"; return 1; }
    return 0
}
