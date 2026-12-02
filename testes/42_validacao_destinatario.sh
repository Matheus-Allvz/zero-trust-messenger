#!/usr/bin/env bash
# Grupo "Mensagens" (Etapa 4 e 5, REQ-009): o envio é interrompido quando o pacote do destinatário não
# tem cadeia válida, está fora da validade ou o certificado foi revogado.
# Carregado por testar.sh depois de 41_recebimento.sh (usa _cli, _enviar_cli, _n_caixa, _senha_reg,
# _py_registro, _garantir_registro, _reregistra).
#
# Como se fabrica o pacote ruim sem tocar no código do produto: o teste troca, direto no volume do
# servidor (montado no cliente em /simulacao/servidor), o pacote de bruno por outro cujo certificado
# tem a mesma chave P-256 de bruno (assim as assinaturas e a fixação de chaves continuam coerentes e
# a única falha é a que se quer provar). O pacote original é guardado antes e restaurado no fim.
GRUPO_ARQUIVO="Mensagens"

_PAC_BRUNO=/simulacao/servidor/pacotes/bruno.json
_PAC_BRUNO_COPIA=/tmp/teste-pacote-bruno-original.json

_pac_guarda() { _cli cp "$_PAC_BRUNO" "$_PAC_BRUNO_COPIA"; }
_pac_restaura() { _cli sh -c "[ -f $_PAC_BRUNO_COPIA ] && cp $_PAC_BRUNO_COPIA $_PAC_BRUNO && rm -f $_PAC_BRUNO_COPIA"; }

# _pac_grava_com_cert <PEM>: monta o pacote de bruno com o certificado dado e grava no volume do servidor.
_pac_grava_com_cert() {
    _cli env "E2E_SENHA=$(_senha_reg bruno)" "E2E_CERT=$1" python -I - <<'PY' 2>&1
import datetime as dt, json, os, sys
sys.path.insert(0, "/app")
import cripto
ch = cripto.abrir_arquivo_chaves("bruno", os.environ["E2E_SENHA"], open("/dados/bruno/chaves.enc", "rb").read())
pac = cripto.montar_pacote("bruno", ch, os.environ["E2E_CERT"], dt.datetime.now(dt.timezone.utc))
open("/simulacao/servidor/pacotes/bruno.json", "w").write(json.dumps(pac, ensure_ascii=True, sort_keys=True))
print("gravado")
PY
}

# _envio_deve_falhar <causa esperada na saída> <rotulo>: alice tenta enviar a bruno; nada pode chegar.
_envio_deve_falhar() {
    local causa="$1" rotulo="$2" antes depois saida
    antes="$(_n_caixa bruno)"
    if saida="$(_enviar_cli alice bruno "não deve sair ($rotulo)")"; then
        echo "o envio NÃO foi interrompido ($rotulo): $saida"; return 1
    fi
    printf '%s\n' "$saida" | grep -qiE "$causa" || { echo "o envio falhou, mas não pelo motivo esperado ($rotulo; esperava /$causa/): $saida"; return 1; }
    depois="$(_n_caixa bruno)"
    [ "$antes" = "$depois" ] || { echo "algo foi entregue apesar da interrupção ($rotulo): caixa de bruno $antes -> $depois"; return 1; }
}

AC_009_1_pacote_do_destinatario_sem_cadeia_valida_ate_a_raiz_interrompe_o_envio() {
    _garantir_registro || return 1
    _cli rm -f /dados/alice/estado.enc
    local saida
    # controle positivo: com o pacote verdadeiro o envio acontece (e fixa as chaves de bruno)
    saida="$(_enviar_cli alice bruno "controle")" || { echo "o envio de controle falhou: $saida"; return 1; }
    _pac_guarda || { echo "não guardou o pacote original"; return 1; }
    # certificado de bruno emitido por uma AC falsa (autoassinada), com a chave P-256 verdadeira dele
    local pem rc=0
    pem="$(_cli env "E2E_SENHA=$(_senha_reg bruno)" python -I - <<'PY'
import datetime as dt, os, sys
sys.path.insert(0, "/app")
import cripto
from cryptography import x509
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes, serialization as s
from cryptography.hazmat.primitives.asymmetric import ec
ch = cripto.abrir_arquivo_chaves("bruno", os.environ["E2E_SENHA"], open("/dados/bruno/chaves.enc", "rb").read())
nome = lambda cn: x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])
agora = dt.datetime.now(dt.timezone.utc)
ca = ec.generate_private_key(ec.SECP256R1())
ca_nome = nome("AC Falsa")
folha = (x509.CertificateBuilder().subject_name(nome("bruno")).issuer_name(ca_nome)
         .public_key(ch["p256"].public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(agora - dt.timedelta(days=1)).not_valid_after(agora + dt.timedelta(days=30))
         .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]), critical=False)
         .sign(ca, hashes.SHA256()))
print(folha.public_bytes(s.Encoding.PEM).decode())
PY
)" || { echo "não fabricou o certificado de AC falsa: $pem"; _pac_restaura; return 1; }
    saida="$(_pac_grava_com_cert "$pem")" || { echo "$saida"; _pac_restaura; return 1; }
    _envio_deve_falhar "emissor_invalido|cadeia|emitido" "cadeia sem a raiz" || rc=1
    _pac_restaura
    return $rc
}

AC_009_2_certificado_do_destinatario_fora_da_validade_interrompe_o_envio() {
    _garantir_registro || return 1
    _cli rm -f /dados/alice/estado.enc
    local saida csr pem rc=0
    saida="$(_enviar_cli alice bruno "controle")" || { echo "o envio de controle falhou: $saida"; return 1; }
    _pac_guarda || { echo "não guardou o pacote original"; return 1; }
    # CSR com a chave P-256 verdadeira de bruno, para a AC emitir um certificado já vencido (2024)
    csr="$(_cli env "E2E_SENHA=$(_senha_reg bruno)" python -I - <<'PY'
import os, sys
sys.path.insert(0, "/app")
import cripto, pki
ch = cripto.abrir_arquivo_chaves("bruno", os.environ["E2E_SENHA"], open("/dados/bruno/chaves.enc", "rb").read())
sys.stdout.write(pki.criar_csr(ch["p256"], "bruno").decode())
PY
)" || { echo "não gerou o CSR: $csr"; _pac_restaura; return 1; }
    pem="$(MSYS_NO_PATHCONV=1 docker compose exec -T -e "CSR=$csr" ac bash -s <<'SH' 2>/dev/null | tr -d '\r'
source /ac/scripts/_comum.sh
export SAN_EXT="email:bruno@cerradosaude.lab"
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
printf '%s\n' "$CSR" > "$d/r.csr"
openssl ca -batch -notext -config "$CNF_DIR/intermediaria.cnf" -extensions v3_cliente \
    -startdate 20240101000000Z -enddate 20240201000000Z -passin env:SENHA_INTERMEDIARIA \
    -in "$d/r.csr" -out "$d/c.pem" >/dev/null 2>&1 && cat "$d/c.pem"
SH
)"
    printf '%s' "$pem" | grep -q "BEGIN CERTIFICATE" || { echo "a AC não emitiu o certificado vencido de teste"; _pac_restaura; return 1; }
    saida="$(_pac_grava_com_cert "$pem")" || { echo "$saida"; _pac_restaura; return 1; }
    _envio_deve_falhar "expirado|validade" "certificado vencido" || rc=1
    _pac_restaura
    return $rc
}

AC_009_3_certificado_do_destinatario_na_lcr_interrompe_o_envio() {
    _garantir_registro || return 1
    local saida rc=0
    _cli rm -f /dados/alice/estado.enc
    saida="$(_enviar_cli alice bruno "controle")" || { echo "o envio de controle falhou: $saida"; return 1; }
    # revoga os certificados válidos de bruno (o script recarrega o proxy e publica a LCR nova)
    scripts/revogar.sh --usuario bruno >/dev/null 2>&1 || { echo "scripts/revogar.sh --usuario bruno falhou"; return 1; }
    _envio_deve_falhar "revogado" "certificado revogado" || rc=1
    # Restaura o ambiente: bruno ganha chaves e certificado novos; alice esquece a fixação antiga.
    _reregistra bruno >/dev/null || { echo "re-registro de bruno falhou"; return 1; }
    _cli rm -f /dados/alice/estado.enc
    return $rc
}
