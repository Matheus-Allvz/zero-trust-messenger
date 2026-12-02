# Trecho comum a todos os scripts da AC (carregado com "source"). Roda dentro do contêiner `ac`.
# Segredos e matrícula vêm do ambiente; nada disso fica em arquivo versionado.
set -euo pipefail

# Raiz do projeto dentro do contêiner e pastas de trabalho (volumes ac_dados e pki_publico).
AC_HOME="${AC_HOME:-/ac}"
export PKI_DIR="${PKI_DIR:-$AC_HOME/dados}"      # usado pelos arquivos openssl/*.cnf (volume ac_dados)
PKI_PUBLICO="${PKI_PUBLICO:-/pki}"               # volume pki_publico (só material público)
CNF_DIR="${CNF_DIR:-$AC_HOME/openssl}"
ORG="Rede Cerrado Saude"

# Matrícula: vem do ambiente. Sem ela, usa a reserva 000000 e avisa.
if [ -z "${MATRICULA:-}" ]; then
    MATRICULA=000000
    echo "[PREMISSA] MATRICULA não informada: usando 000000 (CN provisório)." >&2
fi
export MATRICULA

# O openssl expande $ENV::SAN_EXT ao ler intermediaria.cnf, mesmo em comandos que não usam o perfil
# (req, gencrl). Este valor só evita o erro de "variável sem valor"; emitir.sh define o SAN real a cada
# emissão, e o SAN nunca vem do CSR.
export SAN_EXT="${SAN_EXT:-DNS:nao-usado.invalid}"

# Falha com mensagem clara se a variável de senha indicada não estiver definida.
exigir_senha() {
    local nome="$1"
    if [ -z "${!nome:-}" ]; then
        echo "erro: a variável de ambiente $nome (senha da chave) não está definida." >&2
        exit 1
    fi
}

# Prepara a pasta de uma AC para o comando "openssl ca" (idempotente: não apaga nada existente).
preparar_ac() {
    mkdir -p "$1/emitidos"
    [ -f "$1/index.txt" ]  || : > "$1/index.txt"
    [ -f "$1/serial" ]     || openssl rand -hex 8 > "$1/serial"
    [ -f "$1/crlnumber" ]  || echo 1000 > "$1/crlnumber"
}
