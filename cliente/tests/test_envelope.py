import copy
import datetime as dt
import os
import sys
import types

import pytest
from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ed25519, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import cripto  # noqa: E402
import mensageiro  # noqa: E402
import pki  # noqa: E402
from cripto import b64d, b64e, canonizar, gerar_chaves, montar_envelope, montar_pacote  # noqa: E402
from mensageiro import ErroEnvio, enviar_mensagem  # noqa: E402
from test_pki import AGORA, PEM, Pki  # noqa: E402

ESTADO = lambda: {"ids_recebidos": [], "fixados": {}, "historico": []}  # noqa: E731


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


def _abrir(env, chaves_dest, de="alice", para="bruno"):
    """Decifra como o destinatário, SEM usar montar_envelope: confere os parâmetros do protocolo."""
    cab = env["cabecalho"]
    segredo = chaves_dest["x25519"].exchange(x25519.X25519PublicKey.from_public_bytes(b64d(cab["efemera_pub"])))
    chave = HKDF(algorithm=hashes.SHA256(), length=32, salt=b64d(cab["sal"]),
                 info=f"mensageiro-v1|{de}|{para}".encode()).derive(segredo)
    return AESGCM(chave).decrypt(b64d(env["nonce"]), b64d(env["cifrado"]), canonizar(cab)).decode()


@pytest.fixture
def env(alice, bruno):
    return montar_envelope("alice", "bruno", "olá, Bruno ç", alice[0], bruno[1], AGORA)


def test_decifra_pelo_destinatario(env, bruno):
    assert _abrir(env, bruno[0]) == "olá, Bruno ç"


def test_AC_010_1_efemera_nova_a_cada_envio_e_descartada(alice, bruno, monkeypatch):
    geradas = []
    real = x25519.X25519PrivateKey

    class Contador:
        @staticmethod
        def generate():
            k = real.generate()
            geradas.append(k)
            return k

    falso = types.SimpleNamespace(X25519PrivateKey=Contador, X25519PublicKey=x25519.X25519PublicKey)
    monkeypatch.setattr(cripto, "x25519", falso)
    e1 = montar_envelope("alice", "bruno", "x", alice[0], bruno[1], AGORA)
    e2 = montar_envelope("alice", "bruno", "x", alice[0], bruno[1], AGORA)
    assert len(geradas) == 2                                   # uma efêmera por envio
    assert e1["cabecalho"]["efemera_pub"] != e2["cabecalho"]["efemera_pub"]
    # a efêmera pública do cabeçalho é a da chave gerada; a privada não aparece em lugar nenhum do envelope
    from cryptography.hazmat.primitives import serialization as s
    raw = lambda k: k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)  # noqa: E731
    assert b64d(e1["cabecalho"]["efemera_pub"]) == raw(geradas[0])
    priv = geradas[0].private_bytes(s.Encoding.Raw, s.PrivateFormat.Raw, s.NoEncryption())
    assert b64e(priv) not in canonizar(e1).decode()
    # o remetente, com as próprias chaves, não consegue decifrar o que enviou (só o destinatário)
    with pytest.raises(InvalidTag):
        _abrir(e1, {"x25519": alice[0]["x25519"]})


def test_AC_010_2_hkdf_sha256_sal_16_info_e_32_bytes(env, bruno):
    assert len(b64d(env["cabecalho"]["sal"])) == 16
    assert _abrir(env, bruno[0]) == "olá, Bruno ç"             # sal e info corretos => abre
    cab = env["cabecalho"]
    segredo = bruno[0]["x25519"].exchange(x25519.X25519PublicKey.from_public_bytes(b64d(cab["efemera_pub"])))
    for info in (b"mensageiro-v1|bruno|alice", b"mensageiro-v1|alice", b"outro|alice|bruno"):
        chave = HKDF(algorithm=hashes.SHA256(), length=32, salt=b64d(cab["sal"]), info=info).derive(segredo)
        with pytest.raises(InvalidTag):
            AESGCM(chave).decrypt(b64d(env["nonce"]), b64d(env["cifrado"]), canonizar(cab))
    assert cripto.info_hkdf("alice", "bruno") == b"mensageiro-v1|alice|bruno"
    assert len(cripto.derivar_chave_mensagem(b"x" * 32, b"s" * 16, "alice", "bruno")) == 32


def test_AC_010_3_cabecalho_com_os_campos(env):
    cab = env["cabecalho"]
    assert set(cab) == {"versao", "de", "para", "id", "momento", "efemera_pub", "sal"}
    assert (cab["versao"], cab["de"], cab["para"]) == (1, "alice", "bruno")
    assert len(bytes.fromhex(cab["id"])) == 16 and len(cab["id"]) == 32 and cab["id"] == cab["id"].lower()
    assert cab["momento"] == int(AGORA.timestamp()) and isinstance(cab["momento"], int)
    assert len(b64d(cab["efemera_pub"])) == 32


def test_AC_010_4_aes256gcm_nonce_12_e_cabecalho_como_aad(env, bruno):
    assert len(b64d(env["nonce"])) == 12
    cab = env["cabecalho"]
    segredo = bruno[0]["x25519"].exchange(x25519.X25519PublicKey.from_public_bytes(b64d(cab["efemera_pub"])))
    chave = HKDF(algorithm=hashes.SHA256(), length=32, salt=b64d(cab["sal"]), info=b"mensageiro-v1|alice|bruno").derive(segredo)
    assert len(chave) == 32                                    # AES-256
    claro = AESGCM(chave).decrypt(b64d(env["nonce"]), b64d(env["cifrado"]), canonizar(cab))
    assert claro.decode() == "olá, Bruno ç"
    for aad in (b"", canonizar({**cab, "para": "eva"}), canonizar(cab) + b" "):
        with pytest.raises(InvalidTag):
            AESGCM(chave).decrypt(b64d(env["nonce"]), b64d(env["cifrado"]), aad)
    assert len(b64d(env["cifrado"])) == len("olá, Bruno ç".encode()) + 16   # texto + etiqueta GCM


def test_AC_010_5_assinatura_ed25519_sobre_cab_nonce_cifrado(env, alice):
    pub = ed25519.Ed25519PublicKey.from_public_bytes(b64d(alice[1]["corpo"]["ed25519_pub"]))
    cab, nonce, cifrado = canonizar(env["cabecalho"]), b64d(env["nonce"]), b64d(env["cifrado"])
    assert len(b64d(env["assinatura"])) == 64
    pub.verify(b64d(env["assinatura"]), cab + nonce + cifrado)
    for ruim in (cab + cifrado, cab + nonce, nonce + cab + cifrado, cab + nonce + cifrado + b"\0"):
        with pytest.raises(InvalidSignature):
            pub.verify(b64d(env["assinatura"]), ruim)


def test_AC_010_6_campos_do_envelope_e_base64_estrito(env):
    assert set(env) == {"cabecalho", "nonce", "cifrado", "assinatura"}
    for campo in ("nonce", "cifrado", "assinatura"):
        assert b64e(b64d(env[campo])) == env[campo]
    for campo in ("efemera_pub", "sal"):
        assert b64e(b64d(env["cabecalho"][campo])) == env["cabecalho"][campo]


def test_AC_010_8_dois_envios_do_mesmo_texto_diferem_em_tudo(alice, bruno):
    a = montar_envelope("alice", "bruno", "mesmo texto", alice[0], bruno[1], AGORA)
    b = montar_envelope("alice", "bruno", "mesmo texto", alice[0], bruno[1], AGORA)
    for k in ("id", "efemera_pub", "sal"):
        assert a["cabecalho"][k] != b["cabecalho"][k], k
    for k in ("nonce", "cifrado", "assinatura"):
        assert a[k] != b[k], k


def test_texto_ate_8_kib_e_utf8():
    ch, pac = _usuario(Pki(), "bruno")
    ok = montar_envelope("alice", "bruno", "a" * 8192, ch, pac, AGORA)
    assert len(b64d(ok["cifrado"])) == 8192 + 16
    with pytest.raises(cripto.ErroEnvelope):
        montar_envelope("alice", "bruno", "a" * 8193, ch, pac, AGORA)
    with pytest.raises(cripto.ErroEnvelope):
        montar_envelope("alice", "bruno", "\ud800", ch, pac, AGORA)
    with pytest.raises(cripto.ErroEnvelope):
        montar_envelope("Alice", "bruno", "x", ch, pac, AGORA)


# --- fluxo de envio (TDD §7.1) -------------------------------------------------------

class FalsaSessao:
    def __init__(self, icp, pacote, crl=None):
        self.pacote, self.enviados = pacote, []
        self._crl = crl if crl is not None else icp.crl_pem()

    def obter_pacote(self, id_):
        return copy.deepcopy(self.pacote)

    def lcr(self):
        return self._crl

    def enviar_envelope(self, env):
        self.enviados.append(env)
        return {"id": env["cabecalho"]["id"], "armazenamento_id": "0" * 32}


def _enviar(icp, sessao, alice, estado=None, **kw):
    estado = estado if estado is not None else ESTADO()
    return enviar_mensagem(sessao, "alice", "bruno", "oi", alice[0], estado, icp.raiz_pem, icp.inter_pem,
                           kw.pop("agora", AGORA), **kw), estado


def test_envio_feliz_fixa_no_primeiro_contato_e_envia(icp, alice, bruno):
    sessao = FalsaSessao(icp, bruno[1])
    salvos = []
    r, estado = _enviar(icp, sessao, alice, ao_fixar=lambda e: salvos.append(copy.deepcopy(e)))
    assert r["primeiro_contato"] and len(sessao.enviados) == 1
    assert estado["fixados"]["bruno"] == cripto.impressao(bruno[1]) and len(salvos) == 1
    # segundo envio: já fixada e igual, não fixa de novo
    r2, _ = _enviar(icp, sessao, alice, estado, ao_fixar=lambda e: salvos.append(e))
    assert not r2["primeiro_contato"] and len(salvos) == 1 and len(sessao.enviados) == 2


def test_AC_009_4_assinatura_do_pacote_invalida_interrompe(icp, alice, bruno):
    for campo in ("assinatura_ed25519", "assinatura_p256"):
        p = copy.deepcopy(bruno[1])
        b = bytearray(b64d(p[campo]))
        b[-1] ^= 1
        p[campo] = b64e(bytes(b))
        sessao = FalsaSessao(icp, p)
        estado = ESTADO()
        with pytest.raises(ErroEnvio):
            _enviar(icp, sessao, alice, estado)
        assert sessao.enviados == [] and estado["fixados"] == {}   # nada enviado, nada fixado


def test_AC_009_5_vinculo_ed25519_certificado_invalido_interrompe(icp, alice, bruno):
    # Ed25519 trocada por outra, com a assinatura Ed25519 refeita: a assinatura P-256 do certificado não cobre
    outra = ed25519.Ed25519PrivateKey.generate()
    p = copy.deepcopy(bruno[1])
    from cryptography.hazmat.primitives import serialization as s
    p["corpo"]["ed25519_pub"] = b64e(outra.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw))
    p["assinatura_ed25519"] = b64e(outra.sign(canonizar(p["corpo"])))
    sessao = FalsaSessao(icp, p)
    estado = ESTADO()
    with pytest.raises(ErroEnvio) as e:
        _enviar(icp, sessao, alice, estado)
    assert e.value.causa == "assinatura_p256_invalida"
    assert sessao.enviados == [] and estado["fixados"] == {}


def test_falhas_de_validacao_antes_da_cifragem_nao_enviam(icp, alice, bruno, monkeypatch):
    def nao_deve_cifrar(*a, **k):
        raise AssertionError("cifrou apesar da falha de validação")

    monkeypatch.setattr(cripto, "montar_envelope", nao_deve_cifrar)
    # revogado, expirado, outra AC, id errado, LCR vencida, LCR lixo, pacote malformado
    outra = Pki()
    casos = {
        "revogado": FalsaSessao(icp, bruno[1], icp.crl_pem([_serial(bruno[1])])),
        "lcr_vencida": FalsaSessao(icp, bruno[1], icp.crl_pem(fim=0)),
        "lcr_ilegivel": FalsaSessao(icp, bruno[1], b"lixo"),
        "emissor_invalido": FalsaSessao(icp, _usuario(outra, "bruno")[1]),
        "id_diferente": FalsaSessao(icp, _usuario(icp, "eva")[1]),
        "pacote_malformado": FalsaSessao(icp, {"x": 1}),
    }
    for causa, sessao in casos.items():
        estado = ESTADO()
        agora = AGORA + dt.timedelta(seconds=1) if causa == "lcr_vencida" else AGORA
        with pytest.raises(ErroEnvio) as e:
            _enviar(icp, sessao, alice, estado, agora=agora)
        assert e.value.causa == causa, (causa, e.value.causa)
        assert sessao.enviados == [] and estado["fixados"] == {}
    with pytest.raises(ErroEnvio) as e:   # certificado expirado
        _enviar(icp, FalsaSessao(icp, bruno[1], icp.crl_pem(fim=800)), alice, agora=AGORA + dt.timedelta(days=500))
    assert e.value.causa == "expirado"


def _serial(pacote):
    from cryptography import x509
    return x509.load_pem_x509_certificate(pacote["corpo"]["certificado_pem"].encode()).serial_number


def test_chave_fixada_diferente_interrompe_sem_a_opcao_explicita(icp, alice, bruno):
    novo = _usuario(icp, "bruno")                               # Bruno "trocou" as chaves e o certificado
    estado = ESTADO()
    estado["fixados"]["bruno"] = cripto.impressao(bruno[1])
    sessao = FalsaSessao(icp, novo[1])
    with pytest.raises(ErroEnvio) as e:
        _enviar(icp, sessao, alice, estado)
    assert e.value.causa == "chave_alterada" and "ALERTA" in str(e.value)
    assert sessao.enviados == [] and estado["fixados"]["bruno"] == cripto.impressao(bruno[1])
    # com a confirmação explícita: envia e atualiza a impressão
    r, estado = _enviar(icp, sessao, alice, estado, aceitar_chave_nova=True)
    assert r["troca"] and len(sessao.enviados) == 1
    assert estado["fixados"]["bruno"] == cripto.impressao(novo[1])


def test_fixacao_vem_antes_da_cadeia(icp, alice, bruno):
    # pacote com chaves diferentes E cadeia inválida (outra AC): o alerta de chave alterada vem primeiro
    outra = Pki()
    novo = _usuario(outra, "bruno")
    estado = ESTADO()
    estado["fixados"]["bruno"] = cripto.impressao(bruno[1])
    with pytest.raises(ErroEnvio) as e:
        _enviar(icp, FalsaSessao(icp, novo[1]), alice, estado)
    assert e.value.causa == "chave_alterada"


def test_chave_nova_aceita_mas_pacote_invalido_nao_fixa(icp, alice, bruno):
    outra = Pki()
    novo = _usuario(outra, "bruno")
    estado = ESTADO()
    estado["fixados"]["bruno"] = cripto.impressao(bruno[1])
    sessao = FalsaSessao(icp, novo[1])
    with pytest.raises(ErroEnvio) as e:
        _enviar(icp, sessao, alice, estado, aceitar_chave_nova=True)
    assert e.value.causa == "emissor_invalido"
    assert sessao.enviados == [] and estado["fixados"]["bruno"] == cripto.impressao(bruno[1])


def test_texto_grande_interrompe_antes_da_rede(icp, alice, bruno):
    class SemRede:
        def __getattr__(self, nome):
            raise AssertionError("usou a rede")

    with pytest.raises(ErroEnvio) as e:
        enviar_mensagem(SemRede(), "alice", "bruno", "a" * 9000, alice[0], ESTADO(), icp.raiz_pem, icp.inter_pem, AGORA)
    assert e.value.causa == "texto_grande"


def test_estado_persistido_cifrado(tmp_path, monkeypatch):
    senha = os.urandom(6).hex()
    est = mensageiro.carregar_estado(str(tmp_path), "alice", senha)
    assert est == {"ids_recebidos": [], "fixados": {}, "historico": []}
    est["fixados"]["bruno"] = "ab" * 32
    mensageiro.salvar_estado(str(tmp_path), "alice", senha, est)
    assert b"bruno" not in (tmp_path / "estado.enc").read_bytes()
    assert mensageiro.carregar_estado(str(tmp_path), "alice", senha)["fixados"] == {"bruno": "ab" * 32}
    with pytest.raises(cripto.ErroAbertura):
        mensageiro.carregar_estado(str(tmp_path), "alice", senha + "x")
