import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cripto  # noqa: E402
import mensageiro  # noqa: E402


@pytest.fixture
def dados(tmp_path, monkeypatch):
    monkeypatch.setattr(mensageiro, "DIR_DADOS", str(tmp_path))
    monkeypatch.setenv("MENSAGEIRO_SENHA", os.urandom(8).hex())
    return tmp_path


def test_registrar_grava_csr_e_chaves_e_recusa_repetir(dados, capsys):
    assert mensageiro.main(["registrar", "alice"]) == 0
    chaves = (dados / "alice" / "chaves.enc").read_bytes()
    assert (dados / "alice" / "csr.pem").exists()
    assert mensageiro.main(["registrar", "alice"]) == 1       # não sobrescreve
    assert (dados / "alice" / "chaves.enc").read_bytes() == chaves
    assert "já está registrado" in capsys.readouterr().err


def test_registrar_interrompido_entre_os_arquivos_pode_ser_refeito(dados, monkeypatch):
    def cai(*a, **k):
        raise OSError("disco cheio")

    with monkeypatch.context() as m:
        m.setattr(cripto, "cifrar_arquivo_chaves", cai)
        assert mensageiro.main(["registrar", "alice"]) == 1
    assert (dados / "alice" / "csr.pem").exists()              # CSR foi gravado primeiro
    assert not (dados / "alice" / "chaves.enc").exists()       # ainda não "registrado"
    assert mensageiro.main(["registrar", "alice"]) == 0         # a próxima execução funciona


def test_erro_inesperado_vai_para_o_log_sem_traceback(dados, monkeypatch, capsys):
    def explode(args):
        raise RuntimeError("boom")

    monkeypatch.setattr(mensageiro, "cmd_publicar", explode)
    assert mensageiro.main(["publicar", "alice"]) == 1
    err = capsys.readouterr().err
    assert "veja mensageiro.log" in err and "Traceback" not in err and "boom" not in err
    log = (dados / "alice" / "mensageiro.log").read_text()
    assert "publicar: erro inesperado RuntimeError: boom" in log


def test_id_invalido_e_recusado(dados, capsys):
    assert mensageiro.main(["registrar", "Alice"]) == 1
    assert mensageiro.main(["registrar", "alice\n"]) == 1      # fullmatch: o \n final não passa
    assert not any(dados.iterdir())
