import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cripto import b64d, b64e, canonizar, carregar_json  # noqa: E402


def test_canonizar_ordena_chaves_sem_espacos():
    assert canonizar({"b": 1, "a": "x"}) == b'{"a":"x","b":1}'


def test_canonizar_ascii_com_escapes():
    assert canonizar({"t": "ç"}) == b'{"t":"\\u00e7"}'


def test_canonizar_independe_da_ordem_de_insercao():
    assert canonizar({"a": 1, "b": {"y": 1, "x": 2}}) == canonizar({"b": {"x": 2, "y": 1}, "a": 1})


@pytest.mark.parametrize("ruim", [1.5, True, None, b"x", {1: "a"}])
def test_canonizar_rejeita_tipos_fora_de_string_e_inteiro(ruim):
    with pytest.raises(TypeError):
        canonizar({"k": ruim} if not isinstance(ruim, dict) else ruim)


def test_b64_ida_e_volta():
    assert b64d(b64e(b"\x00\xff\x10")) == b"\x00\xff\x10"


@pytest.mark.parametrize("ruim", ["AA", "AAA", "AA==\n", "A A=", "AB==", "!!!!", "AAA=="])
def test_b64d_estrito_rejeita(ruim):
    with pytest.raises(ValueError):
        b64d(ruim)


def test_carregar_json_rejeita_chave_repetida():
    with pytest.raises(ValueError):
        carregar_json(b'{"a":1,"a":2}')
