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
