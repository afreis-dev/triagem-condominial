import json

import pytest
import requests

from lib.whatsapp import enviar_mensagem_whatsapp


@pytest.fixture(autouse=True)
def configurar_envio(monkeypatch):
    monkeypatch.setenv("EVOLUTION_API_URL", "http://localhost:8081")
    monkeypatch.setenv("EVOLUTION_INSTANCE", "Teste")
    monkeypatch.setenv("EVOLUTION_API_KEY", "chave-de-teste")
    monkeypatch.setenv("EVOLUTION_TIMEOUT", "5")


def resposta(status, conteudo):
    resultado = requests.Response()
    resultado.status_code = status
    resultado._content = json.dumps(conteudo).encode()
    return resultado


def test_envia_texto_e_retorna_apenas_aceite(monkeypatch):
    chamadas = []

    def enviar(url, **opcoes):
        chamadas.append((url, opcoes))
        return resposta(201, {"key": {"id": "XYZ789"}, "status": "PENDING"})

    monkeypatch.setattr(requests, "post", enviar)
    resultado = enviar_mensagem_whatsapp({"destinatario": "+55 (11) 99999-9999", "texto": "Teste"})
    assert resultado == {"ok": True, "mensagemId": "XYZ789", "status": "aceita_pelo_provedor"}
    assert chamadas == [("http://localhost:8081/message/sendText/Teste", {
        "headers": {"apikey": "chave-de-teste"},
        "json": {"number": "5511999999999", "text": "Teste"},
        "timeout": 5.0,
    })]


@pytest.mark.parametrize("dados", [
    {"destinatario": "grupo@g.us", "texto": "Teste"},
    {"destinatario": "123", "texto": "Teste"},
    {"destinatario": "(11) 99999-9999", "texto": "Teste"},
    {"destinatario": "1133334444", "texto": "Teste"},
    {"destinatario": "5511999999999", "texto": "  "},
])
def test_rejeita_entrada_invalida_sem_chamar_provedor(monkeypatch, dados):
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: pytest.fail("não deve enviar"))
    assert enviar_mensagem_whatsapp(dados)["ok"] is False


@pytest.mark.parametrize("falha", [
    requests.Timeout(),
    resposta(503, {"error": "indisponível"}),
    resposta(200, {"status": "PENDING"}),
])
def test_trata_falhas_sem_expor_resposta_ou_chave(monkeypatch, falha):
    def enviar(*args, **kwargs):
        if isinstance(falha, Exception):
            raise falha
        return falha

    monkeypatch.setattr(requests, "post", enviar)
    assert enviar_mensagem_whatsapp({"destinatario": "5511999999999", "texto": "Teste"}) == {
        "ok": False, "erros": {"envio": "Não foi possível enviar a mensagem"},
    }


def test_falha_sem_configuracao(monkeypatch):
    monkeypatch.delenv("EVOLUTION_INSTANCE")
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: pytest.fail("não deve enviar"))
    assert enviar_mensagem_whatsapp({"destinatario": "5511999999999", "texto": "Teste"})["ok"] is False
