import copy
import datetime as dt
import itertools
import os
import sys

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import cripto  # noqa: E402
import mensageiro  # noqa: E402
import pki  # noqa: E402
from cripto import MensagemDescartada, abrir_envelope, b64d, b64e, canonizar, gerar_chaves, montar_envelope, montar_pacote  # noqa: E402
from test_pki import AGORA, PEM, Pki  # noqa: E402


@pytest.fixture(scope="module")
def icp():
    return Pki()


def _usuario(icp, id_):
    chaves = gerar_chaves()
    cert = icp.folha(id_, chaves["p256"]).public_bytes(PEM).decode()
    return chaves, montar_pacote(id_, chaves, cert, AGORA)


@pytest.fixture(scope="module")
def alice(icp):
    return _usuario(icp, "alice")


@pytest.fixture(scope="module")
def bruno(icp):
    return _usuario(icp, "bruno")


@pytest.fixture(scope="module")
def eva(icp):
    return _usuario(icp, "eva")


def _estado():
    return {"ids_recebidos": [], "fixados": {}, "historico": []}


def _resolver(pacote, erro=None):
    def r(de):
        if erro:
            raise erro
        return pacote
    return r


def _assinar_de_novo(env, chaves_de):
    cab = canonizar(env["cabecalho"])
    env["assinatura"] = b64e(chaves_de["ed25519"].sign(cab + b64d(env["nonce"]) + b64d(env["cifrado"])))


def _bit(b64texto):
    bruto = bytearray(b64d(b64texto))
    bruto[0] ^= 1
    return b64e(bytes(bruto))


def _construir(falhas, alice, bruno, eva, texto="oi bruno"):
    """Envelope de alice para bruno que falha exatamente nas verificações de `falhas` (conjunto de 0 a 6)."""
    agora_env = AGORA - dt.timedelta(days=10) if 4 in falhas else AGORA
    para, pac_para = ("eva", eva[1]) if 1 in falhas else ("bruno", bruno[1])
    env = montar_envelope("alice", para, texto, alice[0], pac_para, agora_env)
    if 6 in falhas:
        env["cifrado"] = _bit(env["cifrado"])
        _assinar_de_novo(env, alice[0])
    if 3 in falhas:
        env["assinatura"] = _bit(env["assinatura"])
    estado = _estado()
    if 5 in falhas:
        estado["ids_recebidos"].append(env["cabecalho"]["id"])
    if 0 in falhas:
        del env["nonce"]
    erro = pki.ErroPki("revogado", "certificado revogado") if 2 in falhas else None
    return env, estado, _resolver(alice[1], erro)


CODIGOS = ["malformado", "destinatario_nao_confere", "pacote_remetente_invalido", "assinatura_invalida",
           "fora_da_janela", "mensagem_repetida", "decifragem_falhou"]


def _abrir(env, bruno, estado, resolver, agora=AGORA):
    return abrir_envelope(env, "bruno", bruno[0], estado, resolver, agora)


def test_mensagem_valida_e_aceita_e_so_entao_altera_o_estado(alice, bruno, eva):
    env, estado, res = _construir(set(), alice, bruno, eva, "olá ç")
    assert _abrir(env, bruno, estado, res) == "olá ç"
    assert estado["ids_recebidos"] == [env["cabecalho"]["id"]]
    assert estado["fixados"] == {"alice": cripto.impressao(alice[1])}
    assert estado["historico"] == [{"id": env["cabecalho"]["id"], "de": "alice",
                                    "momento": int(AGORA.timestamp()), "texto": "olá ç"}]


def test_AC_011_1_cada_verificacao_descarta_com_o_codigo_da_tabela(alice, bruno, eva):
    for i, codigo in enumerate(CODIGOS):
        env, estado, res = _construir({i}, alice, bruno, eva)
        with pytest.raises(MensagemDescartada) as e:
            _abrir(env, bruno, estado, res)
        assert e.value.codigo == codigo, (i, e.value.codigo)
        assert estado == {**_estado(), "ids_recebidos": estado["ids_recebidos"]}  # nada fixado nem no histórico
        if i != 5:
            assert estado["ids_recebidos"] == []                                   # id só entra depois das 6


@pytest.mark.parametrize("i,j", list(itertools.combinations(range(7), 2)))
def test_AC_011_1_ordem_provada_com_duas_falhas(alice, bruno, eva, i, j):
    env, estado, res = _construir({i, j}, alice, bruno, eva)
    with pytest.raises(MensagemDescartada) as e:
        _abrir(env, bruno, estado, res)
    assert e.value.codigo == CODIGOS[i], (i, j, e.value.codigo)


def test_AC_011_2_destinatario_diferente_descarta(alice, bruno, eva):
    env, estado, res = _construir({1}, alice, bruno, eva)
    with pytest.raises(MensagemDescartada) as e:
        _abrir(env, bruno, estado, res)
    assert e.value.codigo == "destinatario_nao_confere" and e.value.motivo == "destinatário não confere"


def test_AC_011_4_assinatura_ed25519_que_nao_confere_descarta(alice, bruno, eva):
    env, estado, res = _construir(set(), alice, bruno, eva)
    for campo in ("nonce", "cifrado", "assinatura"):
        ruim = copy.deepcopy(env)
        ruim[campo] = _bit(ruim[campo])
        with pytest.raises(MensagemDescartada) as e:
            _abrir(ruim, bruno, _estado(), res)
        assert e.value.codigo == "assinatura_invalida"
    ruim = copy.deepcopy(env)                                  # cabeçalho trocado por outro valor válido do mesmo tipo
    ruim["cabecalho"]["sal"] = b64e(os.urandom(16))
    with pytest.raises(MensagemDescartada) as e:
        _abrir(ruim, bruno, _estado(), res)
    assert e.value.codigo == "assinatura_invalida"
    # assinada por outra pessoa (Eva forjando "alice")
    eva_chaves = gerar_chaves()
    forjado = montar_envelope("alice", "bruno", "x", eva_chaves, bruno[1], AGORA)
    with pytest.raises(MensagemDescartada) as e:
        _abrir(forjado, bruno, _estado(), _resolver(alice[1]))
    assert e.value.codigo == "assinatura_invalida"


def test_AC_011_5_janela_de_tempo(alice, bruno):
    def com(delta):
        env = montar_envelope("alice", "bruno", "t", alice[0], bruno[1], AGORA + delta)
        return _abrir(env, bruno, _estado(), _resolver(alice[1]))

    assert com(-dt.timedelta(days=6, hours=23)) == "t"
    assert com(dt.timedelta(minutes=4, seconds=50)) == "t"
    for delta in (-dt.timedelta(days=7, seconds=5), dt.timedelta(minutes=5, seconds=5)):
        with pytest.raises(MensagemDescartada) as e:
            com(delta)
        assert e.value.codigo == "fora_da_janela"
    env = montar_envelope("alice", "bruno", "t", alice[0], bruno[1], AGORA)      # carimbo absurdo, assinado
    env["cabecalho"]["momento"] = 2 ** 62
    _assinar_de_novo(env, alice[0])
    with pytest.raises(MensagemDescartada) as e:
        _abrir(env, bruno, _estado(), _resolver(alice[1]))
    assert e.value.codigo == "fora_da_janela"


def test_AC_011_6_id_ja_registrado_e_repetida(alice, bruno, eva):
    env, estado, res = _construir(set(), alice, bruno, eva)
    assert _abrir(env, bruno, estado, res) == "oi bruno"
    with pytest.raises(MensagemDescartada) as e:
        _abrir(env, bruno, estado, res)
    assert e.value.codigo == "mensagem_repetida" and e.value.motivo == "mensagem repetida"
    assert estado["ids_recebidos"].count(env["cabecalho"]["id"]) == 1 and len(estado["historico"]) == 1


def test_AC_011_7_decifragem_gcm_com_aad_que_falha_descarta(alice, bruno, eva):
    env, estado, res = _construir({6}, alice, bruno, eva)      # cifrado corrompido, mas re-assinado
    with pytest.raises(MensagemDescartada) as e:
        _abrir(env, bruno, estado, res)
    assert e.value.codigo == "decifragem_falhou" and estado["ids_recebidos"] == []
    # nonce trocado e re-assinado: também não autentica
    env = montar_envelope("alice", "bruno", "x", alice[0], bruno[1], AGORA)
    env["nonce"] = b64e(os.urandom(12))
    _assinar_de_novo(env, alice[0])
    with pytest.raises(MensagemDescartada) as e:
        _abrir(env, bruno, _estado(), _resolver(alice[1]))
    assert e.value.codigo == "decifragem_falhou"


def test_AC_011_8_assinatura_e_verificada_antes_de_decifrar(alice, bruno, eva, monkeypatch):
    chamadas = []

    class Espiao:
        def __init__(self, chave):
            self._real = AESGCM(chave)

        def decrypt(self, *a, **k):
            chamadas.append(1)
            return self._real.decrypt(*a, **k)

    ruim = _construir({3}, alice, bruno, eva)
    boa = _construir(set(), alice, bruno, eva)
    monkeypatch.setattr(cripto, "AESGCM", Espiao)          # só depois de montar os envelopes (que também cifram)
    env, estado, res = ruim
    with pytest.raises(MensagemDescartada) as e:
        _abrir(env, bruno, estado, res)
    assert e.value.codigo == "assinatura_invalida" and chamadas == []      # nem tentou decifrar
    env, estado, res = boa
    assert _abrir(env, bruno, estado, res) == "oi bruno" and chamadas == [1]


def test_AC_012_1_motivos_em_termos_uteis(alice, bruno, eva):
    esperado = {
        "malformado": "mensagem malformada",
        "destinatario_nao_confere": "destinatário não confere",
        "pacote_remetente_invalido": "pacote do remetente inválido (lcr)",
        "assinatura_invalida": "assinatura inválida",
        "fora_da_janela": "mensagem fora da janela de tempo",
        "mensagem_repetida": "mensagem repetida",
        "decifragem_falhou": "não foi possível decifrar",
    }
    for i, codigo in enumerate(CODIGOS):
        env, estado, res = _construir({i}, alice, bruno, eva)
        with pytest.raises(MensagemDescartada) as e:
            _abrir(env, bruno, estado, res)
        assert e.value.motivo == esperado[codigo], codigo
        assert str(e.value) == e.value.motivo
        assert e.value.detalhe and e.value.detalhe not in e.value.motivo      # detalhe técnico separado do motivo


def test_AC_012_3_chave_derivada_e_zerada(alice, bruno, eva, monkeypatch):
    boa = _construir(set(), alice, bruno, eva)
    corrompida = _construir({6}, alice, bruno, eva)
    capturadas = []
    real = cripto.derivar_chave_mensagem

    def captura(*a, **k):
        chave = real(*a, **k)
        capturadas.append(chave)
        assert any(chave)                                      # com conteúdo enquanto em uso
        return chave

    monkeypatch.setattr(cripto, "derivar_chave_mensagem", captura)   # só depois de montar os envelopes
    env, estado, res = boa
    assert _abrir(env, bruno, estado, res) == "oi bruno"
    assert len(capturadas) == 1 and isinstance(capturadas[0], bytearray) and not any(capturadas[0])
    env, estado, res = corrompida                              # também zerada quando a decifragem falha
    with pytest.raises(MensagemDescartada):
        _abrir(env, bruno, estado, res)
    assert len(capturadas) == 2 and not any(capturadas[1])


# --- verificação 2: pacote do remetente ----------------------------------------------

@pytest.mark.parametrize("causa,sub", [
    ("emissor_invalido", "cadeia"), ("cn_diferente_do_id", "cadeia"), ("eku_invalido", "cadeia"),
    ("expirado", "validade"), ("ainda_nao_valido", "validade"),
    ("lcr_vencida", "lcr"), ("lcr_ilegivel", "lcr"), ("revogado", "lcr"),
    ("assinatura_p256_invalida", "vinculo"), ("assinatura_ed25519_invalida", "vinculo"), ("id_diferente", "vinculo"),
    ("pacote_ausente", "busca"),
])
def test_subcausas_do_pacote_do_remetente(alice, bruno, eva, causa, sub):
    env, estado, _ = _construir(set(), alice, bruno, eva)
    with pytest.raises(MensagemDescartada) as e:
        _abrir(env, bruno, estado, _resolver(alice[1], pki.ErroPki(causa, "x")))
    assert e.value.codigo == "pacote_remetente_invalido"
    assert e.value.motivo == f"pacote do remetente inválido ({sub})"


def test_primeiro_contato_fixa_so_apos_as_seis_e_chave_diferente_descarta(icp, alice, bruno, eva):
    # falha na 6: nada é fixado
    env, estado, res = _construir({6}, alice, bruno, eva)
    with pytest.raises(MensagemDescartada):
        _abrir(env, bruno, estado, res)
    assert estado["fixados"] == {}
    # aceita: fixa
    env, estado, res = _construir(set(), alice, bruno, eva)
    _abrir(env, bruno, estado, res)
    assert estado["fixados"]["alice"] == cripto.impressao(alice[1])
    # Alice troca as chaves (certificado válido da mesma AC): chave_alterada
    nova = _usuario(icp, "alice")
    env2 = montar_envelope("alice", "bruno", "agora com chave nova", nova[0], bruno[1], AGORA)
    with pytest.raises(MensagemDescartada) as e:
        _abrir(env2, bruno, estado, _resolver(nova[1]))
    assert e.value.motivo == "pacote do remetente inválido (chave_alterada)"
    assert estado["fixados"]["alice"] == cripto.impressao(alice[1]) and len(estado["historico"]) == 1


def test_forma_do_envelope(alice, bruno, eva):
    env, _, res = _construir(set(), alice, bruno, eva)
    variantes = []
    for campo in ("nonce", "cifrado", "assinatura"):
        v = copy.deepcopy(env)
        del v[campo]
        variantes.append(v)
    for campo, valor in (("versao", 2), ("versao", True), ("de", "Alice"), ("id", "AB" * 16), ("id", "ab"),
                         ("momento", "1"), ("momento", -1), ("momento", 1.5), ("efemera_pub", b64e(b"curto")),
                         ("sal", "!!")):
        v = copy.deepcopy(env)
        v["cabecalho"][campo] = valor
        variantes.append(v)
    v = copy.deepcopy(env)
    v["cabecalho"]["extra"] = "x"
    variantes.append(v)
    v = copy.deepcopy(env)
    v["nonce"] = b64e(b"123")
    variantes.append(v)
    v = copy.deepcopy(env)
    v["cifrado"] = b64e(b"curto")
    variantes.append(v)
    variantes += ["texto", None, [], {}]
    for v in variantes:
        with pytest.raises(MensagemDescartada) as e:
            _abrir(v, bruno, _estado(), res)
        assert e.value.codigo == "malformado", v


def test_eva_nao_decifra_a_mensagem_de_bruno(alice, bruno, eva):
    # Alice -> Bruno; Eva tenta abrir como Eva e também tenta decifrar direto com a X25519 dela
    env, _, res = _construir(set(), alice, bruno, eva)
    with pytest.raises(MensagemDescartada) as e:
        abrir_envelope(env, "eva", eva[0], _estado(), res, AGORA)
    assert e.value.codigo == "destinatario_nao_confere"
    from cryptography.exceptions import InvalidTag
    cab = env["cabecalho"]
    segredo = eva[0]["x25519"].exchange(cripto.x25519.X25519PublicKey.from_public_bytes(b64d(cab["efemera_pub"])))
    for para in ("bruno", "eva"):
        chave = cripto.derivar_chave_mensagem(segredo, b64d(cab["sal"]), "alice", para)
        with pytest.raises(InvalidTag):
            AESGCM(bytes(chave)).decrypt(b64d(env["nonce"]), b64d(env["cifrado"]), canonizar(cab))


# --- caixa de entrada (receber) -------------------------------------------------------

class FalsaSessao:
    def __init__(self, icp, pacotes, itens):
        self.pacotes, self.itens, self._crl = pacotes, itens, icp.crl_pem()
        self.apagados = []

    def obter_pacote(self, id_):
        if id_ not in self.pacotes:
            raise mensageiro.rede.ErroRede(404, "nao_encontrado", "pacote inexistente")
        return copy.deepcopy(self.pacotes[id_])

    def lcr(self):
        return self._crl


def test_processar_caixa_em_ordem_e_apaga_todos_os_processados(icp, alice, bruno, eva):
    boa = montar_envelope("alice", "bruno", "primeira", alice[0], bruno[1], AGORA)
    adulterada = montar_envelope("alice", "bruno", "segunda", alice[0], bruno[1], AGORA)
    adulterada["cifrado"] = _bit(adulterada["cifrado"])
    de_eva = montar_envelope("eva", "bruno", "da eva", eva[0], bruno[1], AGORA)
    lixo = {"cabecalho": "x"}
    itens = [{"armazenamento_id": f"{n:032x}", "envelope": e} for n, e in enumerate([boa, adulterada, de_eva, lixo, boa])]
    sessao = FalsaSessao(icp, {"alice": alice[1], "eva": eva[1]}, itens)
    estado = _estado()
    res = mensageiro._resolvedor(sessao, icp.raiz_pem, icp.inter_pem, AGORA)
    resultados, ids = mensageiro.processar_caixa(itens, "bruno", bruno[0], estado, res, AGORA)
    assert [r[0] for r in resultados] == ["ok", "descartada", "ok", "descartada", "descartada"]
    assert resultados[0][4] == "primeira" and resultados[2][4] == "da eva"
    assert [r[1].codigo for r in resultados if r[0] == "descartada"] == [
        "assinatura_invalida", "malformado", "mensagem_repetida"]
    assert ids == [f"{n:032x}" for n in range(5)]              # todos (aceitos e descartados) serão apagados
    assert estado["fixados"].keys() == {"alice", "eva"} and len(estado["historico"]) == 2


def test_remetente_sem_pacote_e_lcr_invalida(icp, alice, bruno):
    env = montar_envelope("alice", "bruno", "x", alice[0], bruno[1], AGORA)
    itens = [{"armazenamento_id": "0" * 32, "envelope": env}]
    sem_pacote = FalsaSessao(icp, {}, itens)
    r, _ = mensageiro.processar_caixa(itens, "bruno", bruno[0], _estado(),
                                      mensageiro._resolvedor(sem_pacote, icp.raiz_pem, icp.inter_pem, AGORA), AGORA)
    assert r[0][1].motivo == "pacote do remetente inválido (busca)"
    vencida = FalsaSessao(icp, {"alice": alice[1]}, itens)
    r, _ = mensageiro.processar_caixa(itens, "bruno", bruno[0], _estado(), mensageiro._resolvedor(
        vencida, icp.raiz_pem, icp.inter_pem, AGORA + dt.timedelta(days=40)), AGORA)
    assert r[0][1].motivo == "pacote do remetente inválido (lcr)"


def test_tela_e_log_nao_deixam_controle_nem_quebra_de_linha_passar():
    assert mensageiro._tela("oi\x1b[2J\x07 ok\n2a linha\t!") == "oi\\u001b[2J\\u0007 ok\n2a linha\t!"
    campo = mensageiro._campo_log("x\nINJETADO 2026 fim")
    assert "\n" not in campo and len(campo) <= 120


def test_historico_e_estado_guardam_so_cifrado(tmp_path, monkeypatch):
    senha = os.urandom(6).hex()
    est = mensageiro.carregar_estado(str(tmp_path), "bruno", senha)
    est["historico"].append({"id": "ab" * 16, "de": "alice", "momento": 1, "texto": "texto-secreto-xyz"})
    mensageiro.salvar_estado(str(tmp_path), "bruno", senha, est)
    assert b"texto-secreto-xyz" not in (tmp_path / "estado.enc").read_bytes()
    assert mensageiro.carregar_estado(str(tmp_path), "bruno", senha)["historico"][0]["texto"] == "texto-secreto-xyz"
