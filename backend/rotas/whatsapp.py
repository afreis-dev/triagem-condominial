import hmac
import logging
import os
import re

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

router = APIRouter()
registro = logging.getLogger(__name__)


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


def _chatbot_permitido(whatsapp_id):
    """O recebimento é livre; respostas automáticas exigem ativação e lista fechada."""
    if os.getenv("CHATBOT_ATIVO", "").strip().lower() != "true":
        return False
    def numero_br(valor):
        digitos = re.sub(r"\D", "", valor)
        if len(digitos) in (10, 11):
            digitos = "55" + digitos
        return digitos if re.fullmatch(r"55[0-9]{10,11}", digitos) else None

    remetente = numero_br(whatsapp_id)
    permitidos = {numero_br(item) for item in os.getenv("CHATBOT_NUMEROS_PERMITIDOS", "").split(",")}
    return remetente is not None and remetente in permitidos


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
    if resultado.get("nova") is True and _chatbot_permitido(dados["whatsappId"]):
        try:
            from lib.atendimento import atender
            from lib.whatsapp import enviar_mensagem_whatsapp

            atender(dados, enviar=enviar_mensagem_whatsapp)
        except Exception:
            registro.exception("falha ao atender mensagem %s", dados["mensagemId"])
    return resultado
