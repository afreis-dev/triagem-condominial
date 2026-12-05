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


def _texto_das(resposta):
    return " ".join(r["texto"] for r in resposta["respostas"])


def _resolver_fake(mapa):
    return lambda referencia: mapa.get(referencia)


def test_emergencia_responde_telefones_e_abre_sem_perguntar():
    abertas = []
    resposta = processar_mensagem(_msg("tem cheiro de gás no bloco B"), abrir_chamado=_abrir_fake(abertas))
    assert resposta["acao"] == "abrir_emergencia"
    assert resposta["estado"] == "concluido"
    texto = _texto_das(resposta)
    assert "192" in texto and "193" in texto and "190" in texto
    assert "não substitui" in texto
    assert "TS-000123" in texto
    assert len(abertas) == 1


def test_fora_de_emergencia_com_local_oferece_enviar_ou_explicar():
    resposta = processar_mensagem(_msg("lâmpada queimada no hall"))
    assert resposta["acao"] == "oferecer_envio"
    assert resposta["estado"] == "aguardando_confirmacao"
    texto = _texto_das(resposta)
    assert "Enviar assim" in texto and "Explicar melhor" in texto


def test_sem_local_pergunta_onde_com_opcoes():
    resposta = processar_mensagem(_msg("tá vazando água"))
    assert resposta["acao"] == "perguntar_local"
    assert resposta["estado"] == "aguardando_local"
    assert "garagem" in _texto_das(resposta).lower()


def test_depois_de_informar_o_local_oferece_envio():
    primeira = processar_mensagem(_msg("tá vazando água", "m1"))
    segunda = processar_mensagem(_msg("garagem", "m2"), primeira["conversa"])
    assert segunda["acao"] == "oferecer_envio"
    assert segunda["conversa"]["local"] == "garagem"


def test_enviar_assim_abre_o_chamado_com_protocolo():
    abertas = []
    primeira = processar_mensagem(_msg("lâmpada queimada no hall", "m1"))
    segunda = processar_mensagem(_msg("1", "m2"), primeira["conversa"], abrir_chamado=_abrir_fake(abertas))
    assert segunda["acao"] == "chamado_aberto"
    assert segunda["estado"] == "concluido"
    assert "TS-000123" in _texto_das(segunda)
    assert abertas[0]["descricao"] == "lâmpada queimada no hall"


def test_explicar_melhor_pede_detalhe_e_depois_abre():
    abertas = []
    primeira = processar_mensagem(_msg("barulho no apartamento", "m1"))
    segunda = processar_mensagem(_msg("2", "m2"), primeira["conversa"])
    assert segunda["acao"] == "pedir_detalhe"
    terceira = processar_mensagem(_msg("é vazamento no teto", "m3"), segunda["conversa"], abrir_chamado=_abrir_fake(abertas))
    assert terceira["acao"] == "chamado_aberto"
    assert "vazamento no teto" in abertas[0]["descricao"]


def test_resolve_o_condominio_pela_instancia_e_segue():
    resolver = _resolver_fake({"triagem": 42})
    resposta = processar_mensagem(_msg("tá vazando água"), resolver_condominio=resolver)
    assert resposta["acao"] == "perguntar_local"
    assert resposta["conversa"]["condominio_id"] == 42


def test_sem_condominio_resolvido_pergunta_o_codigo():
    resolver = _resolver_fake({})
    resposta = processar_mensagem(_msg("tá vazando água"), resolver_condominio=resolver)
    assert resposta["acao"] == "perguntar_condominio"
    assert resposta["estado"] == "aguardando_condominio"
    assert resposta["conversa"]["descricao"] == "tá vazando água"


def test_codigo_valido_resolve_e_continua_de_onde_parou():
    resolver = _resolver_fake({"vista-verde": 9})
    primeira = processar_mensagem(_msg("tá vazando água", "m1"), resolver_condominio=resolver)
    segunda = processar_mensagem(_msg("vista-verde", "m2"), primeira["conversa"], resolver_condominio=resolver)
    assert segunda["acao"] == "perguntar_local"
    assert segunda["conversa"]["condominio_id"] == 9
    assert segunda["conversa"]["descricao"] == "tá vazando água"


def test_codigo_invalido_pede_de_novo_sem_sair_do_estado():
    resolver = _resolver_fake({})
    primeira = processar_mensagem(_msg("tá vazando água", "m1"), resolver_condominio=resolver)
    segunda = processar_mensagem(_msg("codigo-errado", "m2"), primeira["conversa"], resolver_condominio=resolver)
    assert segunda["acao"] == "condominio_nao_encontrado"
    assert segunda["estado"] == "aguardando_condominio"


def test_depois_de_concluir_agradecimento_nao_abre_outro_chamado():
    abertas = []
    primeira = processar_mensagem(_msg("tem cheiro de gás no bloco B", "m1"), abrir_chamado=_abrir_fake(abertas))
    assert primeira["estado"] == "concluido"
    segunda = processar_mensagem(_msg("obrigado! o gás já parou", "m2"), primeira["conversa"], abrir_chamado=_abrir_fake(abertas))
    assert segunda["acao"] == "oferecer_novo"
    assert segunda["estado"] == "inicio"
    assert len(abertas) == 1


def test_depois_de_concluir_nova_descricao_recomeca_o_fluxo():
    abertas = []
    primeira = processar_mensagem(_msg("lâmpada queimada no hall", "m1"))
    segunda = processar_mensagem(_msg("1", "m2"), primeira["conversa"], abrir_chamado=_abrir_fake(abertas))
    assert segunda["estado"] == "concluido"
    terceira = processar_mensagem(_msg("obrigado", "m3"), segunda["conversa"])
    assert terceira["acao"] == "oferecer_novo"
    quarta = processar_mensagem(_msg("tá vazando água", "m4"), terceira["conversa"], abrir_chamado=_abrir_fake(abertas))
    assert quarta["acao"] == "perguntar_local"
    assert len(abertas) == 1


def test_mensagem_duplicada_nao_avanca_a_conversa():
    abertas = []
    primeira = processar_mensagem(_msg("lâmpada queimada no hall", "m1"))
    repetida = processar_mensagem(_msg("lâmpada queimada no hall", "m1"), primeira["conversa"], abrir_chamado=_abrir_fake(abertas))
    assert repetida["acao"] == "repetir"
    assert abertas == []
