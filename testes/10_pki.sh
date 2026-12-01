#!/usr/bin/env bash
# Grupo "PKI" (Etapa 2, REQ-002 e REQ-004): raiz, intermediária, proteção das chaves e LCR.
# Carregado por testar.sh; cada função AC_* é um teste (código 0 = OK).
# Pré-condição: `docker compose up -d` já foi executado e o .env existe (scripts/gerar_env.sh).
# A AC é criada na primeira vez que um destes testes roda (os scripts são idempotentes).
GRUPO_ARQUIVO="PKI"

# Executa um comando bash dentro do serviço ac (o ambiente do contêiner traz senhas e matrícula).
# MSYS_NO_PATHCONV evita que o Git Bash no Windows converta caminhos como /ac/... em C:/Program Files/...
_ac() { MSYS_NO_PATHCONV=1 docker compose exec -T ac bash -c "$1"; }

# Garante que raiz e intermediária existem; cria se faltarem. Falha com mensagem clara sem senhas.
_pki_pronta() {
    _ac '[ -s /ac/dados/raiz/raiz.crt ] && [ -s /ac/dados/inter/inter.crt ] && [ -s /pki/crl.pem ]' 2>/dev/null && return 0
    _ac '[ -n "${SENHA_RAIZ:-}" ] && [ -n "${SENHA_INTERMEDIARIA:-}" ]' 2>/dev/null \
        || { echo "senhas da AC vazias no serviço ac: rode scripts/gerar_env.sh e docker compose up -d"; return 1; }
    _ac '/ac/scripts/criar_raiz.sh >/dev/null && /ac/scripts/criar_intermediaria.sh >/dev/null' \
        || { echo "falha ao criar a AC (criar_raiz.sh / criar_intermediaria.sh)"; return 1; }
}

# Texto de um campo do certificado dentro do contêiner ac.
_cert() { _ac "openssl x509 -in $1 -noout $2"; }

AC_002_1_raiz_p384_autoassinada_10_anos() {
    _pki_pronta || return 1
    local curva ini fim dias subj emis
    curva="$(_ac 'openssl x509 -in /ac/dados/raiz/raiz.crt -noout -text | grep "ASN1 OID"' | awk '{print $NF}' | tr -d '\r')"
    [ "$curva" = "secp384r1" ] || { echo "curva da raiz: ${curva:-?} (esperado secp384r1)"; return 1; }
    subj="$(_cert /ac/dados/raiz/raiz.crt -subject | tr -d '\r')"
    emis="$(_cert /ac/dados/raiz/raiz.crt -issuer | tr -d '\r')"
    [ "${subj#subject=}" = "${emis#issuer=}" ] || { echo "raiz não é autoassinada: $subj / $emis"; return 1; }
    _ac 'openssl verify -CAfile /ac/dados/raiz/raiz.crt /ac/dados/raiz/raiz.crt' >/dev/null \
        || { echo "assinatura da raiz não confere com a própria chave"; return 1; }
    dias="$(_ac 's=$(date -d "$(openssl x509 -in /ac/dados/raiz/raiz.crt -noout -startdate | cut -d= -f2)" +%s); e=$(date -d "$(openssl x509 -in /ac/dados/raiz/raiz.crt -noout -enddate | cut -d= -f2)" +%s); echo $(( (e - s) / 86400 ))' | tr -d '\r')"
    [ "$dias" -ge 3649 ] && [ "$dias" -le 3651 ] || { echo "validade da raiz: $dias dias (esperado ≈ 3650)"; return 1; }
}

AC_002_2_raiz_com_basic_constraints_critico_ca_true() {
    _pki_pronta || return 1
    local saida
    saida="$(_ac 'openssl x509 -in /ac/dados/raiz/raiz.crt -noout -ext basicConstraints' | tr -d '\r')"
    echo "$saida" | grep -q "Basic Constraints: critical" || { echo "basicConstraints não é crítico: $saida"; return 1; }
    echo "$saida" | grep -q "CA:TRUE" || { echo "basicConstraints sem CA:TRUE: $saida"; return 1; }
}

AC_002_3_raiz_com_key_usage_critico_cert_sign_e_crl_sign() {
    _pki_pronta || return 1
    local saida
    saida="$(_ac 'openssl x509 -in /ac/dados/raiz/raiz.crt -noout -ext keyUsage' | tr -d '\r')"
    echo "$saida" | grep -q "Key Usage: critical" || { echo "keyUsage não é crítico: $saida"; return 1; }
    echo "$saida" | grep -q "Certificate Sign" || { echo "keyUsage sem keyCertSign: $saida"; return 1; }
    echo "$saida" | grep -q "CRL Sign" || { echo "keyUsage sem cRLSign: $saida"; return 1; }
}

AC_002_4_cn_da_raiz_tem_a_matricula_do_ambiente() {
    _pki_pronta || return 1
    local mat cn
    mat="$(_ac 'echo "${MATRICULA:-000000}"' | tr -d '\r')"
    cn="$(_ac 'openssl x509 -in /ac/dados/raiz/raiz.crt -noout -subject -nameopt multiline | grep commonName' | sed 's/^ *commonName *= *//' | tr -d '\r')"
    [ "$cn" = "AC Raiz Mensageiro $mat" ] || { echo "CN da raiz: '$cn' (esperado 'AC Raiz Mensageiro $mat')"; return 1; }
}

AC_002_5_intermediaria_p256_ca_true_pathlen_0_emitida_pela_raiz() {
    _pki_pronta || return 1
    local curva bc issuer_raiz subj_raiz
    curva="$(_ac 'openssl x509 -in /pki/intermediaria.pem -noout -text | grep "ASN1 OID"' | awk '{print $NF}' | tr -d '\r')"
    [ "$curva" = "prime256v1" ] || { echo "curva da intermediária: ${curva:-?} (esperado prime256v1)"; return 1; }
    bc="$(_ac 'openssl x509 -in /pki/intermediaria.pem -noout -ext basicConstraints' | tr -d '\r')"
    echo "$bc" | grep -q "CA:TRUE" && echo "$bc" | grep -q "pathlen:0" \
        || { echo "basicConstraints da intermediária: $bc (esperado CA:TRUE, pathlen:0)"; return 1; }
    issuer_raiz="$(_cert /pki/intermediaria.pem -issuer | tr -d '\r')"
    subj_raiz="$(_cert /pki/raiz.pem -subject | tr -d '\r')"
    [ "${issuer_raiz#issuer=}" = "${subj_raiz#subject=}" ] || { echo "emissor da intermediária ≠ raiz: $issuer_raiz"; return 1; }
    _ac 'openssl verify -CAfile /pki/raiz.pem /pki/intermediaria.pem' >/dev/null \
        || { echo "openssl verify da intermediária contra a raiz falhou"; return 1; }
}

AC_002_6_chave_da_raiz_so_nos_scripts_de_criacao() {
    # Nenhum script rotineiro (emissão, revogação, LCR...) pode usar a chave ou a senha da raiz.
    local dir permitidos usados extras="" f
    dir="$(dirname "${BASH_SOURCE[0]}")/../ac/scripts"
    permitidos="criar_raiz.sh criar_intermediaria.sh"
    usados="$(grep -lE 'raiz\.key|SENHA_RAIZ|raiz\.cnf' "$dir"/*.sh 2>/dev/null | xargs -n1 basename 2>/dev/null)"
    for f in $usados; do
        case " $permitidos " in *" $f "*) ;; *) extras="$extras $f";; esac
    done
    [ -z "$extras" ] || { echo "scripts que usam a raiz além de criar_raiz/criar_intermediaria:$extras"; return 1; }
    # E a raiz tem que de fato ser usada nos dois scripts de criação (o teste não pode passar vazio).
    echo "$usados" | grep -qx "criar_raiz.sh" || { echo "criar_raiz.sh não referencia a chave da raiz?"; return 1; }
}

AC_002_7_chaves_da_raiz_e_da_intermediaria_cifradas() {
    _pki_pronta || return 1
    local k cab
    for k in /ac/dados/raiz/raiz.key /ac/dados/inter/inter.key; do
        cab="$(_ac "head -1 $k" | tr -d '\r')"
        [ "$cab" = "-----BEGIN ENCRYPTED PRIVATE KEY-----" ] || { echo "$k começa com '$cab' (esperado ENCRYPTED PRIVATE KEY)"; return 1; }
        # Sem a senha correta a chave não abre.
        if _ac "openssl pkey -in $k -passin pass:senha-errada-de-teste -noout" >/dev/null 2>&1; then
            echo "$k abriu com senha errada"
            return 1
        fi
    done
    # Nenhuma chave privada no volume público.
    if _ac 'grep -l "PRIVATE KEY" /pki/* 2>/dev/null' | grep -q .; then
        echo "há chave privada em pki_publico"
        return 1
    fi
}

AC_004_5_crl_contem_as_listas_da_raiz_e_da_intermediaria() {
    _pki_pronta || return 1
    local n
    n="$(_ac 'grep -c "BEGIN X509 CRL" /pki/crl.pem' | tr -d '\r')"
    [ "$n" = "2" ] || { echo "crl.pem tem $n LCR(s) (esperado 2: raiz e intermediária)"; return 1; }
    # Separa as duas LCRs e confere cada uma com a respectiva AC (raiz primeiro, intermediária depois).
    _ac 'd=$(mktemp -d) && awk -v d="$d" "/BEGIN X509 CRL/{n++} {print > (d \"/crl_\" n \".pem\")}" /pki/crl.pem
        openssl crl -in "$d/crl_1.pem" -CAfile /pki/raiz.pem -noout >/dev/null 2>&1 && openssl crl -in "$d/crl_2.pem" -CAfile /pki/intermediaria.pem -noout >/dev/null 2>&1; r=$?; rm -rf "$d"; exit $r' \
        || { echo "as LCRs de crl.pem não verificam com a raiz e a intermediária (nessa ordem)"; return 1; }
}

# ---------------------------------------------------------------------------------------------
# Emissão (REQ-003 e REQ-004). Cada teste cria os seus CSRs de teste dentro do contêiner ac (em
# /tmp, apagados ao fim) e chama emitir.sh como o fluxo real faria: CSR no stdin, PEM no stdout.

# Executa um script bash (lido do stdin da função) dentro do ac; argumentos viram $1, $2...
_acs() { MSYS_NO_PATHCONV=1 docker compose exec -T ac bash -s -- "$@"; }

# Emite um certificado de teste e imprime o texto completo (-text) dele. Uso: _emitido_texto <tipo> <id>
_emitido_texto() {
    _acs "$1" "$2" <<'E'
set -e
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout "$d/k.pem" -out "$d/r.csr" \
    -subj "/C=BR/O=Rede Cerrado Saude/CN=$( [ "$1" = servidor ] && echo mensageiro.lab || echo "$2" )" 2>/dev/null
/ac/scripts/emitir.sh "$1" "$2" < "$d/r.csr" 2>/dev/null > "$d/c.pem"
openssl x509 -in "$d/c.pem" -noout -text
E
}

AC_003_1_servidor_emitido_pela_intermediaria_a_partir_de_csr() {
    _pki_pronta || return 1
    local t
    t="$(_emitido_texto servidor mensageiro.lab)" || { echo "emitir.sh servidor falhou"; return 1; }
    echo "$t" | grep -q "Issuer: .*CN = AC Intermediaria Mensageiro" || { echo "emissor não é a intermediária"; return 1; }
    echo "$t" | grep -q "Subject: .*CN = mensageiro.lab" || { echo "CN do servidor não é mensageiro.lab"; return 1; }
}

AC_003_2_servidor_com_san_dns_mensageiro_lab() {
    _pki_pronta || return 1
    _emitido_texto servidor mensageiro.lab | grep -A1 "Subject Alternative Name" | grep -q "DNS:mensageiro.lab" \
        || { echo "SAN do servidor sem DNS:mensageiro.lab"; return 1; }
}

AC_003_3_servidor_com_eku_server_auth() {
    _pki_pronta || return 1
    local t
    t="$(_emitido_texto servidor mensageiro.lab)"
    echo "$t" | grep -A1 "Extended Key Usage" | grep -q "TLS Web Server Authentication" || { echo "sem serverAuth"; return 1; }
    ! echo "$t" | grep -A1 "Extended Key Usage" | grep -q "Client Authentication" || { echo "servidor com clientAuth"; return 1; }
}

AC_003_4_servidor_com_validade_de_90_dias() {
    _pki_pronta || return 1
    local dias
    dias="$(_acs <<'E'
set -e
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout "$d/k.pem" -out "$d/r.csr" -subj "/C=BR/O=Rede Cerrado Saude/CN=mensageiro.lab" 2>/dev/null
/ac/scripts/emitir.sh servidor mensageiro.lab < "$d/r.csr" 2>/dev/null > "$d/c.pem"
s=$(date -d "$(openssl x509 -in "$d/c.pem" -noout -startdate | cut -d= -f2)" +%s)
e=$(date -d "$(openssl x509 -in "$d/c.pem" -noout -enddate | cut -d= -f2)" +%s)
echo $(( (e - s) / 86400 ))
E
)"
    dias="$(echo "$dias" | tr -d '\r')"
    [ "$dias" = "90" ] || { echo "validade do servidor: $dias dias (esperado 90)"; return 1; }
}

AC_003_5_usuario_com_eku_client_auth() {
    _pki_pronta || return 1
    local t
    t="$(_emitido_texto usuario alice)" || { echo "emitir.sh usuario falhou"; return 1; }
    echo "$t" | grep -A1 "Extended Key Usage" | grep -q "TLS Web Client Authentication" || { echo "sem clientAuth"; return 1; }
    ! echo "$t" | grep -A1 "Extended Key Usage" | grep -qE "Server Authentication|E-mail Protection" || { echo "EKU além de clientAuth"; return 1; }
}

AC_003_6_usuario_com_cn_igual_ao_id() {
    _pki_pronta || return 1
    local id
    for id in alice bruno eva; do
        _emitido_texto usuario "$id" | grep -q "Subject: .*CN = $id\$" || { echo "CN do certificado de $id não é '$id'"; return 1; }
    done
}

AC_003_7_usuario_com_email_no_san() {
    _pki_pronta || return 1
    local id
    for id in alice bruno eva; do
        _emitido_texto usuario "$id" | grep -A1 "Subject Alternative Name" | grep -q "email:$id@cerradosaude.lab" \
            || { echo "SAN de $id sem email:$id@cerradosaude.lab"; return 1; }
    done
}

AC_003_9_openssl_verify_ok_para_servidor_e_usuarios() {
    _pki_pronta || return 1
    local r
    r="$(_acs <<'E'
set -e
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
for par in "servidor mensageiro.lab" "usuario alice" "usuario bruno" "usuario eva"; do
    set -- $par
    openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout "$d/k.pem" -out "$d/r.csr" -subj "/C=BR/O=Rede Cerrado Saude/CN=$2" 2>/dev/null
    /ac/scripts/emitir.sh "$1" "$2" < "$d/r.csr" 2>/dev/null > "$d/c.pem"
    printf '%s: ' "$2"; openssl verify -CAfile /pki/raiz.pem -untrusted /pki/intermediaria.pem "$d/c.pem" | sed 's/.*: //'
done
E
)" || { echo "falha ao emitir ou verificar"; return 1; }
    [ "$(echo "$r" | tr -d '\r' | grep -c ': OK$')" = "4" ] || { echo "$r"; return 1; }
}

AC_003_10_x509_text_mostra_as_extensoes_especificadas() {
    _pki_pronta || return 1
    local t
    t="$(_emitido_texto usuario alice)"
    for ext in "Basic Constraints: critical" "CA:FALSE" "Key Usage: critical" "Digital Signature" "Extended Key Usage" "Subject Alternative Name" "Subject Key Identifier" "Authority Key Identifier"; do
        echo "$t" | grep -q "$ext" || { echo "x509 -text sem '$ext'"; return 1; }
    done
}

AC_004_1_csr_com_assinatura_invalida_e_recusado() {
    _pki_pronta || return 1
    local saida rc
    saida="$(_acs <<'E' 2>&1
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout "$d/k.pem" -out "$d/r.csr" -subj "/C=BR/O=Rede Cerrado Saude/CN=alice" 2>/dev/null
openssl req -in "$d/r.csr" -outform DER -out "$d/r.der"
sz=$(stat -c %s "$d/r.der")
# Troca o último byte da assinatura (o CSR continua legível, mas a assinatura deixa de valer).
head -c $((sz - 1)) "$d/r.der" > "$d/t.der"; printf '\x00' >> "$d/t.der"
openssl req -inform DER -in "$d/t.der" -out "$d/t.csr" 2>/dev/null || cp "$d/r.csr" "$d/t.csr"
/ac/scripts/emitir.sh usuario alice < "$d/t.csr"; echo "rc=$?"
E
)"
    echo "$saida" | tr -d '\r' | grep -q "^rc=3$" || { echo "esperado recusa (rc=3): $saida"; return 1; }
    echo "$saida" | grep -qiE "assinatura do CSR inválida|CSR ilegível" || { echo "mensagem de recusa não explícita: $saida"; return 1; }
}

AC_004_2_csr_que_pede_ca_true_e_recusado() {
    _pki_pronta || return 1
    local saida
    saida="$(_acs <<'E' 2>&1
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
printf '[req]\ndistinguished_name=dn\nprompt=no\nreq_extensions=ext\n[dn]\nC=BR\nO=Rede Cerrado Saude\nCN=alice\n[ext]\nbasicConstraints=critical,CA:TRUE\n' > "$d/c.cnf"
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout "$d/k.pem" -out "$d/r.csr" -config "$d/c.cnf" 2>/dev/null
/ac/scripts/emitir.sh usuario alice < "$d/r.csr"; echo "rc=$?"
E
)"
    echo "$saida" | tr -d '\r' | grep -q "^rc=3$" || { echo "esperado recusa (rc=3): $saida"; return 1; }
    echo "$saida" | grep -q "CA:TRUE" || { echo "mensagem de recusa não cita CA:TRUE: $saida"; return 1; }
}

AC_004_3_base_de_emitidos_com_index_e_copia_por_serial() {
    _pki_pronta || return 1
    local r
    r="$(_acs <<'E'
set -e
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout "$d/k.pem" -out "$d/r.csr" -subj "/C=BR/O=Rede Cerrado Saude/CN=bruno" 2>/dev/null
/ac/scripts/emitir.sh usuario bruno < "$d/r.csr" 2>/dev/null > "$d/c.pem"
s=$(openssl x509 -in "$d/c.pem" -noout -serial | cut -d= -f2)
grep -q "$s" /ac/dados/inter/index.txt && echo "index-ok"
[ -s "/ac/dados/inter/emitidos/$s.pem" ] && cmp -s "$d/c.pem" "/ac/dados/inter/emitidos/$s.pem" && echo "copia-ok"
E
)" || { echo "falha ao emitir"; return 1; }
    echo "$r" | grep -q "index-ok" || { echo "serial emitido não está em index.txt"; return 1; }
    echo "$r" | grep -q "copia-ok" || { echo "sem cópia do certificado por número de série"; return 1; }
}

# Emite um certificado de teste para <id> e imprime o serial (hex). Uso: _emitir_serial <id>
_emitir_serial() {
    _acs "$1" <<'E'
set -e
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout "$d/k.pem" -out "$d/r.csr" -subj "/C=BR/O=Rede Cerrado Saude/CN=$1" 2>/dev/null
/ac/scripts/emitir.sh usuario "$1" < "$d/r.csr" 2>/dev/null > "$d/c.pem"
openssl x509 -in "$d/c.pem" -noout -serial | cut -d= -f2
E
}

AC_004_4_revogar_por_serial_marca_r_e_gera_nova_lcr_com_as_duas_listas() {
    _pki_pronta || return 1
    local serial r
    serial="$(_emitir_serial eva | tr -d '\r')" || { echo "falha ao emitir o certificado de teste"; return 1; }
    # serial em minúsculas e com 0x: o script normaliza.
    r="$(_acs "0x$(echo "$serial" | tr 'A-F' 'a-f')" <<'E' 2>&1
/ac/scripts/revogar.sh "$1" >/dev/null 2>&1; echo "rc=$?"
s=$(echo "${1#0x}" | tr 'a-f' 'A-F')
awk -F'\t' -v s="$s" '$4 == s {print "status=" $1}' /ac/dados/inter/index.txt
n=$(grep -c "BEGIN X509 CRL" /pki/crl.pem); echo "listas=$n"
d=$(mktemp -d); awk -v d="$d" '/BEGIN X509 CRL/{n++} {print > (d "/c" n ".pem")}' /pki/crl.pem
openssl crl -in "$d/c2.pem" -noout -text | grep -qi "Serial Number: $s" && echo "na-lcr=sim" || echo "na-lcr=nao"
openssl crl -in "$d/c1.pem" -CAfile /pki/raiz.pem -noout >/dev/null 2>&1 && openssl crl -in "$d/c2.pem" -CAfile /pki/intermediaria.pem -noout >/dev/null 2>&1 && echo "verifica=sim" || echo "verifica=nao"
rm -rf "$d"
E
)"
    r="$(echo "$r" | tr -d '\r')"
    echo "$r" | grep -q "^rc=0$" || { echo "revogar.sh falhou: $r"; return 1; }
    echo "$r" | grep -q "^status=R$" || { echo "o serial não ficou como R no index.txt: $r"; return 1; }
    echo "$r" | grep -q "^listas=2$" || { echo "crl.pem sem as duas listas: $r"; return 1; }
    echo "$r" | grep -q "^na-lcr=sim$" || { echo "o serial revogado não aparece na LCR da intermediária: $r"; return 1; }
    echo "$r" | grep -q "^verifica=sim$" || { echo "as listas de crl.pem não verificam: $r"; return 1; }
}

AC_004_4_serial_inexistente_ou_ja_revogado_retorna_erro() {
    _pki_pronta || return 1
    local serial r
    r="$(_acs <<'E' 2>&1
/ac/scripts/revogar.sh DEADBEEFDEADBEEF >/dev/null 2>&1; echo "inexistente=$?"
/ac/scripts/revogar.sh nao-e-hex >/dev/null 2>&1; echo "invalido=$?"
E
)"
    r="$(echo "$r" | tr -d '\r')"
    echo "$r" | grep -q "^inexistente=3$" && echo "$r" | grep -q "^invalido=3$" || { echo "esperado código 3 nos dois casos: $r"; return 1; }
    # Já revogado: revogar de novo o mesmo serial também falha.
    serial="$(_emitir_serial eva | tr -d '\r')"
    r="$(_acs "$serial" <<'E' 2>&1
/ac/scripts/revogar.sh "$1" >/dev/null 2>&1; echo "primeira=$?"
/ac/scripts/revogar.sh "$1" >/dev/null 2>&1; echo "segunda=$?"
E
)"
    r="$(echo "$r" | tr -d '\r')"
    echo "$r" | grep -q "^primeira=0$" && echo "$r" | grep -q "^segunda=3$" || { echo "esperado primeira=0 e segunda=3: $r"; return 1; }
}

AC_004_4_revogar_por_usuario_revoga_os_certificados_validos_dele() {
    _pki_pronta || return 1
    local r
    _emitir_serial bruno >/dev/null || { echo "falha ao emitir"; return 1; }
    r="$(_acs <<'E' 2>&1
/ac/scripts/revogar.sh --usuario bruno >/dev/null 2>&1; echo "rc=$?"
echo "validos-bruno=$(awk -F'\t' '$1 == "V" && $6 ~ /CN=bruno$/' /ac/dados/inter/index.txt | wc -l)"
echo "revogados-bruno=$(awk -F'\t' '$1 == "R" && $6 ~ /CN=bruno$/' /ac/dados/inter/index.txt | wc -l)"
/ac/scripts/revogar.sh --usuario bruno >/dev/null 2>&1; echo "de-novo=$?"
E
)"
    r="$(echo "$r" | tr -d '\r')"
    echo "$r" | grep -q "^rc=0$" && echo "$r" | grep -q "^validos-bruno=0$" || { echo "bruno ainda tem certificado válido: $r"; return 1; }
    echo "$r" | grep -qE "^revogados-bruno=[1-9]" || { echo "nenhum certificado de bruno ficou R: $r"; return 1; }
    echo "$r" | grep -q "^de-novo=3$" || { echo "sem certificado válido deveria sair com código 3: $r"; return 1; }
}

AC_004_1_csr_de_chave_fora_de_p256_e_cn_diferente_do_id_sao_recusados() {
    _pki_pronta || return 1
    local saida
    saida="$(_acs <<'E' 2>&1
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-384 -nodes -keyout "$d/k.pem" -out "$d/a.csr" -subj "/C=BR/O=Rede Cerrado Saude/CN=alice" 2>/dev/null
/ac/scripts/emitir.sh usuario alice < "$d/a.csr" >/dev/null; echo "p384-rc=$?"
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout "$d/k2.pem" -out "$d/b.csr" -subj "/C=BR/O=Rede Cerrado Saude/CN=eva" 2>/dev/null
/ac/scripts/emitir.sh usuario bruno < "$d/b.csr" >/dev/null; echo "cn-rc=$?"
E
)"
    echo "$saida" | tr -d '\r' | grep -q "p384-rc=3" || { echo "CSR P-384 não foi recusado: $saida"; return 1; }
    echo "$saida" | tr -d '\r' | grep -q "cn-rc=3" || { echo "CSR com CN ≠ id não foi recusado: $saida"; return 1; }
}

# ---------------------------------------------------------------------------------------------
# Orquestração da PKI no hospedeiro (REQ-015, AC-015.1).

# Número de série da raiz atual (vazio se ainda não existe).
_serial_raiz() { _ac 'openssl x509 -in /ac/dados/raiz/raiz.crt -noout -serial 2>/dev/null | cut -d= -f2' 2>/dev/null | tr -d '\r'; }

AC_015_1_inicializar_pki_recriar_roda_duas_vezes_e_a_raiz_muda() {
    local antes s1 s2
    antes="$(_serial_raiz)"
    scripts/inicializar_pki.sh --recriar >/dev/null 2>&1 || { echo "1ª execução de inicializar_pki.sh --recriar falhou"; return 1; }
    s1="$(_serial_raiz)"
    scripts/inicializar_pki.sh --recriar >/dev/null 2>&1 || { echo "2ª execução de inicializar_pki.sh --recriar falhou"; return 1; }
    s2="$(_serial_raiz)"
    [ -n "$s1" ] && [ -n "$s2" ] || { echo "a raiz não existe depois de --recriar"; return 1; }
    [ "$s1" != "$s2" ] || { echo "o serial da raiz não mudou entre as duas execuções ($s1)"; return 1; }
    [ -z "$antes" ] || [ "$antes" != "$s1" ] || { echo "o serial da raiz não mudou na 1ª execução ($antes)"; return 1; }
    _ac 'openssl verify -CAfile /pki/raiz.pem /pki/intermediaria.pem' >/dev/null \
        || { echo "a cadeia recriada não fecha (intermediária não verifica contra a raiz)"; return 1; }
    [ "$(_ac 'grep -c "BEGIN X509 CRL" /pki/crl.pem' | tr -d '\r')" = "2" ] || { echo "crl.pem recriado sem as duas listas"; return 1; }
}

AC_015_1_emitir_servidor_entrega_fullchain_valido_ao_proxy() {
    _pki_pronta || return 1
    local criado=0 r
    # Enquanto o proxy não gera o CSR sozinho (T-009), este teste faz o papel dele: CSR com CN mensageiro.lab.
    if ! docker compose exec -T proxy test -s /proxy/dados/servidor.csr 2>/dev/null; then
        criado=1
        MSYS_NO_PATHCONV=1 docker compose exec -T proxy sh -c 'openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout /tmp/teste_servidor.k -out /proxy/dados/servidor.csr -subj "/C=BR/O=Rede Cerrado Saude/CN=mensageiro.lab" 2>/dev/null' \
            || { echo "não consegui gerar o CSR de teste no proxy"; return 1; }
    fi
    ESPERA_CSR=6 scripts/emitir_servidor.sh >/dev/null 2>&1 || { echo "scripts/emitir_servidor.sh falhou"; return 1; }
    r="$(MSYS_NO_PATHCONV=1 docker compose exec -T proxy sh -c '
        n=$(grep -c "BEGIN CERTIFICATE" /proxy/dados/fullchain.pem); echo "certs=$n"
        openssl verify -CAfile /pki/raiz.pem -untrusted /pki/intermediaria.pem /proxy/dados/fullchain.pem | sed "s/.*: /verify=/"
        openssl x509 -in /proxy/dados/fullchain.pem -noout -ext subjectAltName | grep -o "DNS:mensageiro.lab" | head -1' | tr -d '\r')"
    if [ "$criado" = 1 ]; then
        MSYS_NO_PATHCONV=1 docker compose exec -T proxy sh -c 'rm -f /tmp/teste_servidor.k /proxy/dados/servidor.csr /proxy/dados/fullchain.pem' >/dev/null 2>&1
    fi
    echo "$r" | grep -q "^certs=2$" || { echo "fullchain.pem deveria ter 2 certificados (servidor + intermediária): $r"; return 1; }
    echo "$r" | grep -q "^verify=OK$" || { echo "fullchain.pem não verifica contra a raiz: $r"; return 1; }
    echo "$r" | grep -q "DNS:mensageiro.lab" || { echo "certificado do servidor sem SAN DNS:mensageiro.lab: $r"; return 1; }
}
