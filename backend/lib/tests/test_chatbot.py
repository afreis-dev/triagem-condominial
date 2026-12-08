import pytest

from lib import chatbot
from lib.chatbot import processar_mensagem


@pytest.fixture(autouse=True)
def risco_sem_banco(monkeypatch):
    monkeypatch.setattr(
        chatbot, "_emergencia",
        lambda texto: any(p in texto.lower() for p in ("gás", "gas", "fogo", "incêndio", "fumaça")),
    )


def _msg(texto, mensagem_id="m1"):
    return {"mensagemId": mensagem_id, "instancia": "triagem", "whatsappId": "5511999999999", "texto": texto}


def _abrir_fake(registradas):
    def abrir(dados):
        registradas.append(dados)
        return {"ok": True, "protocolo": "TS-000123", "ocorrenciaId": 123}
    return abrir


def _abrir_falha(dados):
    return {"ok": False, "erros": {"celular": "Informe o celular"}}


def _buscar_fake(id=None, sugestoes=None):
    return lambda referencia: {"id": id, "sugestoes": sugestoes or []}


def _texto_das(resposta):
    return " ".join(r["texto"] for r in resposta["respostas"])


def test_primeiro_contato_pergunta_o_condominio():
    resposta = processar_mensagem(_msg("oi"), buscar_condominio=_buscar_fake())
    assert resposta["acao"] == "perguntar_condominio"
    assert resposta["estado"] == "aguardando_condominio"
    assert "condomínio" in _texto_das(resposta).lower()


def test_codigo_exato_resolve_e_pede_o_problema():
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake(id=9))
    segunda = processar_mensagem(_msg("VV-01", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(id=9))
    assert segunda["acao"] == "perguntar_problema"
    assert segunda["estado"] == "aguardando_descricao"
    assert segunda["conversa"]["condominio_id"] == 9


def test_nome_aproximado_pede_confirmacao_com_bairro():
    sug = [{"id": 9, "nome": "Residencial Aurora", "endereco": "Centro"}]
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake())
    segunda = processar_mensagem(_msg("residencial aurra", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(sugestoes=sug))
    assert segunda["acao"] == "confirmar_condominio"
    texto = _texto_das(segunda)
    assert "Residencial Aurora" in texto and "Centro" in texto


def test_confirma_sim_resolve_e_pede_o_problema():
    sug = [{"id": 9, "nome": "Residencial Aurora", "endereco": "Centro"}]
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake())
    segunda = processar_mensagem(_msg("aurora", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(sugestoes=sug))
    terceira = processar_mensagem(_msg("sim", "m3"), segunda["conversa"])
    assert terceira["acao"] == "perguntar_problema"
    assert terceira["conversa"]["condominio_id"] == 9


def test_confirma_nao_tenta_a_proxima_e_depois_pede_de_novo():
    sug = [
        {"id": 9, "nome": "Residencial Aurora", "endereco": None},
        {"id": 10, "nome": "Residencial Aura", "endereco": None},
    ]
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake())
    segunda = processar_mensagem(_msg("aur", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(sugestoes=sug))
    terceira = processar_mensagem(_msg("não", "m3"), segunda["conversa"])
    assert terceira["acao"] == "confirmar_condominio"
    assert "Residencial Aura" in _texto_das(terceira)
    quarta = processar_mensagem(_msg("não", "m4"), terceira["conversa"])
    assert quarta["acao"] == "condominio_nao_encontrado"
    assert quarta["estado"] == "aguardando_condominio"


def test_apos_a_descricao_oferece_explicar_ou_abrir():
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake(id=9))
    segunda = processar_mensagem(_msg("VV-01", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(id=9))
    terceira = processar_mensagem(_msg("a lâmpada queimou", "m3"), segunda["conversa"])
    assert terceira["acao"] == "oferecer_opcoes"
    texto = _texto_das(terceira)
    assert "Explicar ocorrência" in texto and "Abrir chamado" in texto


def test_abrir_chamado_abre_com_o_texto_e_protocolo():
    abertas = []
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake(id=9))
    segunda = processar_mensagem(_msg("VV-01", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(id=9))
    terceira = processar_mensagem(_msg("a lâmpada queimou", "m3"), segunda["conversa"])
    quarta = processar_mensagem(_msg("2", "m4"), terceira["conversa"], abrir_chamado=_abrir_fake(abertas))
    assert quarta["acao"] == "chamado_aberto"
    assert quarta["estado"] == "concluido"
    assert "TS-000123" in _texto_das(quarta)
    assert abertas[0]["descricao"] == "a lâmpada queimou"
    assert abertas[0]["condominioId"] == 9


def test_explicar_pede_detalhe_e_depois_abre():
    abertas = []
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake(id=9))
    segunda = processar_mensagem(_msg("VV-01", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(id=9))
    terceira = processar_mensagem(_msg("barulho estranho", "m3"), segunda["conversa"])
    quarta = processar_mensagem(_msg("1", "m4"), terceira["conversa"])
    assert quarta["acao"] == "pedir_detalhe"
    quinta = processar_mensagem(_msg("é vazamento no teto do hall", "m5"), quarta["conversa"], abrir_chamado=_abrir_fake(abertas))
    assert quinta["acao"] == "chamado_aberto"
    assert "vazamento no teto" in abertas[0]["descricao"]


def test_emergencia_manda_socorro_antes_de_perguntar_o_condominio():
    resposta = processar_mensagem(_msg("tem cheiro de gás"), buscar_condominio=_buscar_fake(id=9))
    assert resposta["acao"] == "perguntar_condominio"
    texto = _texto_das(resposta)
    assert "192" in texto and "193" in texto and "190" in texto


def test_morador_com_condominio_e_emergencia_abre_na_hora():
    abertas = []
    estado = {"nome": "inicio", "condominio_id": 9}
    resposta = processar_mensagem(_msg("tem cheiro de gás no hall"), estado, abrir_chamado=_abrir_fake(abertas))
    assert resposta["acao"] == "abrir_emergencia"
    assert len(abertas) == 1


def test_morador_que_ja_tem_condominio_nao_pergunta_de_novo():
    estado = {"nome": "inicio", "condominio_id": 9}
    resposta = processar_mensagem(_msg("a lâmpada queimou"), estado)
    assert resposta["acao"] == "oferecer_opcoes"
    assert resposta["conversa"]["condominio_id"] == 9


def test_trocar_condominio_pergunta_de_novo():
    estado = {"nome": "aguardando_descricao", "condominio_id": 9}
    resposta = processar_mensagem(_msg("trocar condomínio"), estado, buscar_condominio=_buscar_fake(id=9))
    assert resposta["acao"] == "perguntar_condominio"
    assert resposta["conversa"]["condominio_id"] is None


def test_depois_de_concluir_agradecimento_nao_abre_outro():
    abertas = []
    estado = {"nome": "concluido", "condominio_id": 9}
    resposta = processar_mensagem(_msg("obrigado! o gás já parou"), estado, abrir_chamado=_abrir_fake(abertas))
    assert resposta["acao"] == "oferecer_novo"
    assert resposta["estado"] == "inicio"
    assert abertas == []


def test_falha_ao_abrir_nao_diz_registrado_e_mantem_o_estado():
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake(id=9))
    segunda = processar_mensagem(_msg("VV-01", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(id=9))
    terceira = processar_mensagem(_msg("a lâmpada queimou", "m3"), segunda["conversa"])
    quarta = processar_mensagem(_msg("2", "m4"), terceira["conversa"], abrir_chamado=_abrir_falha)
    assert quarta["acao"] == "falha_abrir"
    assert quarta["estado"] != "concluido"
    assert "registrado" not in _texto_das(quarta).lower()


def test_falha_ao_abrir_na_emergencia_manda_socorro_e_avisa():
    estado = {"nome": "inicio", "condominio_id": 9}
    resposta = processar_mensagem(_msg("tem cheiro de gás no hall"), estado, abrir_chamado=_abrir_falha)
    assert resposta["acao"] == "falha_abrir"
    assert resposta["estado"] != "concluido"
    texto = _texto_das(resposta)
    assert "192" in texto
    assert "registrei" not in texto.lower()


def test_mensagem_duplicada_nao_avanca_a_conversa():
    abertas = []
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake(id=9))
    segunda = processar_mensagem(_msg("VV-01", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(id=9))
    terceira = processar_mensagem(_msg("a lâmpada queimou", "m3"), segunda["conversa"])
    repetida = processar_mensagem(_msg("a lâmpada queimou", "m3"), terceira["conversa"], abrir_chamado=_abrir_fake(abertas))
    assert repetida["acao"] == "repetir"
    assert abertas == []
