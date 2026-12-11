import pytest
from fastapi.testclient import TestClient

import main
import rotas.whatsapp as modulo


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("WHATSAPP_WEBHOOK_SECRET", "segredo-de-teste")
    monkeypatch.setenv("CHATBOT_ATIVO", "false")
    return TestClient(main.app)


@pytest.fixture
def evento():
    return {
        "event": "messages.upsert",
        "instance": "Teste",
        "data": {
            "key": {"id": "ABC123", "remoteJid": "5511999999999@s.whatsapp.net", "fromMe": False},
            "message": {"conversation": "Tem um vazamento no bloco A"},
        },
    }


def enviar(cliente, evento, segredo="segredo-de-teste"):
    return cliente.post(
        "/integracoes/whatsapp/webhook",
        json=evento,
        headers={"X-Webhook-Secret": segredo} if segredo is not None else {},
    )


@pytest.mark.parametrize("segredo", [None, "incorreto"])
def test_rejeita_webhook_sem_segredo_valido(cliente, evento, monkeypatch, segredo):
    monkeypatch.setattr(modulo, "registrar_mensagem", lambda dados: pytest.fail("não deve registrar"))
    assert enviar(cliente, evento, segredo).status_code == 401


def test_falha_fechada_sem_configuracao(cliente, evento, monkeypatch):
    monkeypatch.delenv("WHATSAPP_WEBHOOK_SECRET")
    assert enviar(cliente, evento).status_code == 503


def test_normaliza_texto_e_encaminha_ao_servico(cliente, evento, monkeypatch):
    recebidas = []

    def registrar(dados):
        recebidas.append(dados)
        return {"ok": True, "mensagemId": dados["mensagemId"], "nova": True}

    monkeypatch.setattr(modulo, "registrar_mensagem", registrar)
    resposta = enviar(cliente, evento)

    assert resposta.status_code == 200
    assert resposta.json() == {"ok": True, "mensagemId": "ABC123", "nova": True}
    assert recebidas == [{
        "mensagemId": "ABC123",
        "instancia": "Teste",
        "whatsappId": "5511999999999",
        "tipo": "texto",
        "texto": "Tem um vazamento no bloco A",
    }]


def test_aceita_texto_estendido(cliente, evento, monkeypatch):
    evento["data"]["message"] = {"extendedTextMessage": {"text": "Mensagem estendida"}}
    monkeypatch.setattr(modulo, "registrar_mensagem", lambda dados: {"ok": True, "texto": dados["texto"]})
    assert enviar(cliente, evento).json() == {"ok": True, "texto": "Mensagem estendida"}


@pytest.mark.parametrize("mudanca", [
    lambda e: e.update(event="connection.update"),
    lambda e: e["data"]["key"].update(fromMe=True),
    lambda e: e["data"].update(message={"imageMessage": {}}),
])
def test_ignora_eventos_fora_do_escopo(cliente, evento, monkeypatch, mudanca):
    mudanca(evento)
    monkeypatch.setattr(modulo, "registrar_mensagem", lambda dados: pytest.fail("não deve registrar"))
    assert enviar(cliente, evento).json() == {"ok": True, "ignorado": True}


@pytest.mark.parametrize("remetente", ["120363000000000000@g.us", "status@broadcast"])
def test_ignora_grupos_e_status(cliente, evento, monkeypatch, remetente):
    evento["data"]["key"]["remoteJid"] = remetente
    monkeypatch.setattr(modulo, "registrar_mensagem", lambda dados: pytest.fail("não deve registrar"))
    assert enviar(cliente, evento).json() == {"ok": True, "ignorado": True}


def test_rejeita_mensagem_sem_identificador(cliente, evento, monkeypatch):
    del evento["data"]["key"]["id"]
    monkeypatch.setattr(modulo, "registrar_mensagem", lambda dados: pytest.fail("não deve registrar"))
    assert enviar(cliente, evento).status_code == 422


@pytest.mark.parametrize("mudanca", [
    lambda e: e.update(data=None),
    lambda e: e["data"].update(key=None),
    lambda e: e.update(instance=""),
    lambda e: e["data"]["key"].update(remoteJid=""),
    lambda e: e["data"]["message"].update(conversation="a" * 2001),
])
def test_rejeita_payload_invalido_sem_registrar(cliente, evento, monkeypatch, mudanca):
    mudanca(evento)
    monkeypatch.setattr(modulo, "registrar_mensagem", lambda dados: pytest.fail("não deve registrar"))
    assert enviar(cliente, evento).status_code == 422


def test_nao_confirma_falha_do_servico(cliente, evento, monkeypatch):
    monkeypatch.setattr(modulo, "registrar_mensagem", lambda dados: {"ok": False})
    assert enviar(cliente, evento).status_code == 503


def test_atende_apenas_mensagem_nova_de_numero_permitido(cliente, evento, monkeypatch):
    monkeypatch.setenv("CHATBOT_ATIVO", "true")
    monkeypatch.setenv("CHATBOT_NUMEROS_PERMITIDOS", "5511999999999")
    chamadas = []
    monkeypatch.setattr(modulo, "registrar_mensagem", lambda dados: {"ok": True, "nova": True})
    import lib.atendimento as atendimento
    monkeypatch.setattr(atendimento, "atender", lambda dados, enviar: chamadas.append(dados))

    assert enviar(cliente, evento).status_code == 200
    assert len(chamadas) == 1

    monkeypatch.setattr(modulo, "registrar_mensagem", lambda dados: {"ok": True, "nova": False})
    assert enviar(cliente, evento).status_code == 200
    assert len(chamadas) == 1

    monkeypatch.setenv("CHATBOT_NUMEROS_PERMITIDOS", "5511988888888")
    monkeypatch.setattr(modulo, "registrar_mensagem", lambda dados: {"ok": True, "nova": True})
    assert enviar(cliente, evento).status_code == 200
    assert len(chamadas) == 1

    monkeypatch.setenv("CHATBOT_NUMEROS_PERMITIDOS", "+55 (11) 99999-9999")
    assert enviar(cliente, evento).status_code == 200
    assert len(chamadas) == 2
