import pytest

from lib import atendimento, chatbot
from lib.atendimento import atender


@pytest.fixture(autouse=True)
def sem_banco(monkeypatch):
    monkeypatch.setattr(chatbot, "_emergencia", lambda texto: False)
    monkeypatch.setattr(atendimento, "buscar_condominio", lambda referencia, conexao: {"id": 1, "sugestoes": []})
    memoria = {}
    monkeypatch.setattr(
        atendimento, "carregar_conversa",
        lambda instancia, whatsapp_id, conexao: memoria.get((instancia, whatsapp_id)),
    )
    monkeypatch.setattr(
        atendimento, "salvar_conversa",
        lambda instancia, whatsapp_id, estado, conexao: memoria.__setitem__((instancia, whatsapp_id), estado),
    )
    return memoria


class _ConexaoFake:
    def __init__(self):
        self.commits = 0
        self.rollbacks = 0

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        pass


def _msg(texto, mensagem_id):
    return {"mensagemId": mensagem_id, "instancia": "triagem", "whatsappId": "5511999999999", "texto": texto}


def test_mantem_a_conversa_entre_mensagens_e_envia_pro_morador():
    enviadas = []
    primeira = atender(_msg("oi", "m1"), _ConexaoFake(), enviar=enviadas.append)
    assert primeira["acao"] == "perguntar_condominio"

    segunda = atender(_msg("vista verde", "m2"), _ConexaoFake(), enviar=enviadas.append)
    assert segunda["acao"] == "perguntar_problema"
    assert segunda["conversa"]["condominio_id"] == 1
    assert all(d["destinatario"] == "5511999999999" for d in enviadas)


def test_conclui_a_conversa_e_abre_o_chamado(monkeypatch):
    abertas = []

    def abrir(dados, conexao=None):
        abertas.append(dados)
        return {"ok": True, "protocolo": "TS-000777"}

    monkeypatch.setattr(atendimento, "criar_ocorrencia_por_chat", abrir)
    enviadas = []

    atender(_msg("oi", "m1"), _ConexaoFake())
    atender(_msg("vista verde", "m2"), _ConexaoFake())
    atender(_msg("lâmpada queimada no hall", "m3"), _ConexaoFake())
    resultado = atender(_msg("2", "m4"), _ConexaoFake(), enviar=enviadas.append)

    assert resultado["acao"] == "chamado_aberto"
    assert abertas and abertas[0]["condominioId"] == 1
    assert any("TS-000777" in d["texto"] for d in enviadas)


def test_envia_so_depois_do_commit():
    conexao = _ConexaoFake()
    momentos = []
    atender(_msg("oi", "m1"), conexao, enviar=lambda d: momentos.append(conexao.commits))
    assert conexao.commits == 1
    assert momentos == [1]


def test_falha_ao_salvar_conversa_faz_rollback_e_nao_envia(monkeypatch):
    def explode(instancia, whatsapp_id, estado, conexao):
        raise RuntimeError("falha no banco")

    monkeypatch.setattr(atendimento, "salvar_conversa", explode)
    conexao = _ConexaoFake()
    enviadas = []
    with pytest.raises(RuntimeError):
        atender(_msg("oi", "m1"), conexao, enviar=enviadas.append)
    assert conexao.commits == 0
    assert conexao.rollbacks == 1
    assert enviadas == []
