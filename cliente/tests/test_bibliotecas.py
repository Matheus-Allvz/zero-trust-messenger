"""Varredura estática de bibliotecas (AC-018.4) e cobertura dos testes das funções criptográficas (AC-015.8).

AC-018.4: toda operação criptográfica usa biblioteca consolidada (`cryptography`, OpenSSL por trás dela);
nada de algoritmo escrito à mão e nenhuma outra biblioteca de criptografia de terceiros. A varredura lê o
código-fonte do cliente com `ast`, sem importar nada, e reprova qualquer importação fora de:
biblioteca padrão, `cryptography`, `requests` (HTTP/TLS) e os módulos do próprio cliente.

AC-015.8: o repositório tem testes unitários das funções criptográficas do cliente (PDF, §14).
"""
import ast
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent          # cliente/ (no contêiner: /app)
TESTES = RAIZ / "tests"

# Biblioteca padrão do Python (3.10+) e os únicos pacotes de terceiros aceitos no código do cliente.
PADRAO = set(sys.stdlib_module_names)
TERCEIROS_OK = {"cryptography", "requests"}
# Módulos do próprio cliente (os .py ao lado de tests/).
LOCAIS = {p.stem for p in RAIZ.glob("*.py")}

# Bibliotecas de criptografia de terceiros conhecidas: reprovadas mesmo que um dia entrem no ambiente.
PROIBIDAS = {
    "Crypto", "Cryptodome", "nacl", "OpenSSL", "M2Crypto", "rsa", "ecdsa", "pyaes", "pyaes256", "bcrypt",
    "passlib", "argon2", "tink", "gnupg", "pgpy", "paramiko", "jwt", "jose", "tlslite", "ed25519",
    "curve25519", "pure25519", "pycrypto", "scrypt", "hkdf", "pysodium", "libnacl", "umbral", "sslcrypto",
}

# Do hashlib só se aceitam os resumos SHA-2 (nada de MD5/SHA-1, nada de implementação própria).
HASHLIB_OK = {"sha256", "sha384", "sha512"}

# Nomes que denunciam primitiva escrita à mão.
NOMES_SUSPEITOS = re.compile(r"(?i)(sbox|rijndael|keccak|chacha|salsa20|poly1305|xtea|blowfish|"
                             r"mix_?columns|sub_?bytes|shift_?rows|key_?expansion|galois_?mult)")


def importacoes(fonte: str) -> set:
    """Nomes de módulo de topo importados (e chamadas dinâmicas de importação, marcadas com '!')."""
    achados = set()
    arvore = ast.parse(fonte)
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            achados.update(a.name.split(".")[0] for a in no.names)
        elif isinstance(no, ast.ImportFrom):
            if no.level == 0 and no.module:
                achados.add(no.module.split(".")[0])
        elif isinstance(no, ast.Call):
            f = no.func
            if isinstance(f, ast.Name) and f.id == "__import__":
                achados.add("!__import__")
            elif isinstance(f, ast.Attribute) and f.attr == "import_module":
                achados.add("!import_module")
    return achados


def problemas_de_biblioteca(fonte: str, nome: str = "?") -> list:
    """Lista de problemas encontrados em um arquivo-fonte (vazia = aprovado)."""
    erros = []
    for mod in sorted(importacoes(fonte)):
        if mod.startswith("!"):
            erros.append(f"{nome}: importação dinâmica ({mod[1:]}) impede a varredura estática")
        elif mod in PROIBIDAS:
            erros.append(f"{nome}: biblioteca de criptografia fora da lista aceita: {mod}")
        elif mod not in PADRAO and mod not in TERCEIROS_OK and mod not in LOCAIS:
            erros.append(f"{nome}: importa '{mod}', que não é biblioteca padrão, cryptography, requests nem módulo do cliente")
    arvore = ast.parse(fonte)
    for no in ast.walk(arvore):
        if (isinstance(no, ast.Attribute) and isinstance(no.value, ast.Name) and no.value.id == "hashlib"
                and no.attr not in HASHLIB_OK and not no.attr.startswith("_")):
            erros.append(f"{nome}: hashlib.{no.attr} (só {sorted(HASHLIB_OK)} são aceitos)")
        if isinstance(no, (ast.FunctionDef, ast.ClassDef, ast.Name)):
            ident = no.name if isinstance(no, (ast.FunctionDef, ast.ClassDef)) else no.id
            if NOMES_SUSPEITOS.search(ident):
                erros.append(f"{nome}: nome '{ident}' sugere primitiva criptográfica escrita à mão")
    return erros


def fontes_do_cliente():
    arquivos = sorted(RAIZ.glob("*.py"))
    assert arquivos, f"nenhum arquivo .py em {RAIZ}"
    return arquivos


# --------------------------------------------------------------------------- AC-018.4

def test_AC_018_4_codigo_do_cliente_so_importa_cryptography_e_biblioteca_padrao():
    erros = []
    for arq in fontes_do_cliente():
        erros += problemas_de_biblioteca(arq.read_text(encoding="utf-8"), arq.name)
    assert not erros, "\n".join(erros)


def test_AC_018_4_a_criptografia_do_cliente_vem_do_pacote_cryptography():
    """Controle positivo: o código criptográfico de fato importa `cryptography` (a varredura não passa no vazio)."""
    usadores = [a.name for a in fontes_do_cliente() if "cryptography" in importacoes(a.read_text(encoding="utf-8"))]
    assert "cripto.py" in usadores and "pki.py" in usadores, usadores


@pytest.mark.parametrize("fonte", [
    "import Crypto.Cipher.AES",
    "from Cryptodome.Hash import SHA256",
    "from nacl import secret",
    "import pyaes",
    "from OpenSSL import crypto",
    "import rsa",
    "import bcrypt",
    "mod = __import__('Crypto')",
    "import importlib\nimportlib.import_module('nacl')",
    "import hashlib\nhashlib.md5(b'x')",
    "import hashlib\nhashlib.sha1(b'x')",
    "SBOX = [0x63, 0x7c]",
    "def keccak_f(estado):\n    return estado",
    "import um_pacote_qualquer_de_terceiros",
])
def test_AC_018_4_a_varredura_reprova_o_que_nao_e_biblioteca_consolidada(fonte):
    assert problemas_de_biblioteca(fonte, "amostra.py"), f"a varredura deixou passar: {fonte!r}"


@pytest.mark.parametrize("fonte", [
    "import hashlib\nhashlib.sha256(b'x').hexdigest()",
    "from cryptography.hazmat.primitives.ciphers.aead import AESGCM",
    "import requests, ssl, os, json, base64",
    "import cripto\nfrom pki import validar_cadeia",
])
def test_AC_018_4_a_varredura_aceita_o_que_e_permitido(fonte):
    assert problemas_de_biblioteca(fonte, "amostra.py") == []


def test_AC_018_4_requirements_do_cliente_sem_outra_biblioteca_de_criptografia():
    nomes = set()
    for linha in (RAIZ / "requirements.txt").read_text(encoding="utf-8").splitlines():
        linha = linha.split("#")[0].strip()
        if linha:
            nomes.add(re.split(r"[=<>!~\[ ;]", linha, 1)[0].lower())
    assert "cryptography" in nomes
    assert not (nomes & {n.lower() for n in PROIBIDAS}), nomes & {n.lower() for n in PROIBIDAS}
    assert nomes <= {"cryptography", "requests", "pytest"}, f"dependência não prevista: {nomes}"


# --------------------------------------------------------------------------- AC-015.8

ARQUIVOS_DE_TESTE_ESPERADOS = {
    "test_arquivo_chaves.py", "test_canonizacao.py", "test_pacote.py",
    "test_envelope.py", "test_recebimento.py", "test_pki.py",
}


def funcoes_publicas(arquivo: Path) -> list:
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
    return [n.name for n in arvore.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]


def test_AC_015_8_existem_os_arquivos_de_teste_das_funcoes_criptograficas():
    presentes = {p.name for p in TESTES.glob("test_*.py")}
    faltam = ARQUIVOS_DE_TESTE_ESPERADOS - presentes
    assert not faltam, f"faltam arquivos de teste: {sorted(faltam)}"


def test_AC_015_8_toda_funcao_publica_de_cripto_e_pki_e_exercitada_por_algum_teste():
    texto_dos_testes = "\n".join(
        p.read_text(encoding="utf-8") for p in sorted(TESTES.glob("test_*.py")) if p.name != Path(__file__).name
    )
    sem_teste = []
    for modulo in ("cripto.py", "pki.py"):
        for nome in funcoes_publicas(RAIZ / modulo):
            if not re.search(rf"\b{re.escape(nome)}\b", texto_dos_testes):
                sem_teste.append(f"{modulo}:{nome}")
    assert not sem_teste, f"funções sem nenhum teste que as cite: {sem_teste}"


def test_AC_015_8_ha_testes_nomeados_por_ac_para_cada_requisito_unitario():
    """Cada AC [unit] de REQ-007 a REQ-012 tem ao menos um teste com o prefixo dele no nome (usado por `-k`)."""
    unitarios = ["AC_007_3", "AC_007_4", "AC_007_5", "AC_007_6", "AC_007_8", "AC_008_1", "AC_008_2", "AC_008_3",
                 "AC_009_4", "AC_009_5", "AC_010_1", "AC_010_2", "AC_010_3", "AC_010_4", "AC_010_5", "AC_010_6",
                 "AC_010_8", "AC_011_1", "AC_011_2", "AC_011_4", "AC_011_5", "AC_011_6", "AC_011_7", "AC_011_8",
                 "AC_012_1", "AC_012_3", "AC_015_8", "AC_018_4"]
    nomes = set()
    for p in TESTES.glob("test_*.py"):
        nomes.update(re.findall(r"def (test_[A-Za-z0-9_]+)\(", p.read_text(encoding="utf-8")))
    faltam = [ac for ac in unitarios if not any(f"test_{ac}_" in n or n == f"test_{ac}" for n in nomes)]
    assert not faltam, f"ACs unitários sem teste nomeado: {faltam}"
