import hmac
import os

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

router = APIRouter()


def normalizar_mensagem(payload):
    evento = payload.get("event")
    if not isinstance(evento, str) or evento.lower().replace("_", ".") != "messages.upsert":
        return None

    dados = payload.get("data")
    if not isinstance(dados, dict):
        raise HTTPException(status_code=422, detail="Mensagem inválida")
    chave = dados.get("key")
    if not isinstance(chave, dict):
        raise HTTPException(status_code=422, detail="Mensagem inválida")
    if chave.get("fromMe") is True:
        return None

    mensagem = dados.get("message")
    if not isinstance(mensagem, dict):
        return None
    texto = mensagem.get("conversation")
    if not isinstance(texto, str):
        estendida = mensagem.get("extendedTextMessage")
        texto = estendida.get("text") if isinstance(estendida, dict) else None
    if not isinstance(texto, str) or not texto.strip():
        return None

    mensagem_id = chave.get("id")
    instancia = payload.get("instance")
    remetente = chave.get("remoteJid")
    if isinstance(remetente, str) and remetente and not remetente.endswith("@s.whatsapp.net"):
        return None
    if not all(isinstance(valor, str) and valor.strip() for valor in (mensagem_id, instancia, remetente)):
        raise HTTPException(status_code=422, detail="Mensagem inválida")
    whatsapp_id = remetente.removesuffix("@s.whatsapp.net")
    if not whatsapp_id:
        raise HTTPException(status_code=422, detail="Mensagem inválida")
    if len(texto) > 2000:
        raise HTTPException(status_code=422, detail="Mensagem muito longa")

    return {
        "mensagemId": mensagem_id,
        "instancia": instancia,
        "whatsappId": whatsapp_id,
        "tipo": "texto",
        "texto": texto,
    }


def registrar_mensagem(dados):
    from lib.whatsapp import receber_mensagem_whatsapp

    return receber_mensagem_whatsapp(dados)


@router.post("/integracoes/whatsapp/webhook")
def webhook_whatsapp(payload: dict, request: Request):
    segredo = os.getenv("WHATSAPP_WEBHOOK_SECRET")
    if not segredo:
        raise HTTPException(status_code=503, detail="Webhook não configurado")
    recebido = request.headers.get("X-Webhook-Secret", "")
    if not hmac.compare_digest(recebido, segredo):
        raise HTTPException(status_code=401, detail="Webhook não autorizado")

    dados = normalizar_mensagem(payload)
    if dados is None:
        return {"ok": True, "ignorado": True}

    try:
        resultado = registrar_mensagem(dados)
    except ModuleNotFoundError as erro:
        if erro.name != "lib.whatsapp":
            raise
        return JSONResponse(
            status_code=503,
            content={"ok": False, "erros": {"persistencia": "Recebimento indisponível"}},
        )
    if not isinstance(resultado, dict) or resultado.get("ok") is not True:
        return JSONResponse(
            status_code=503,
            content={"ok": False, "erros": {"persistencia": "Recebimento indisponível"}},
        )
    return resultado
