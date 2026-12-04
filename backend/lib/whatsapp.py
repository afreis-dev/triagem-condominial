import logging
import os
import re
from urllib.parse import quote

import requests

from .conexao import conectar


registro = logging.getLogger(__name__)


def enviar_mensagem_whatsapp(dados):
    """Envia texto e confirma somente o aceite da Evolution API."""
    dados = dados if isinstance(dados, dict) else {}
    destinatario = dados.get("destinatario")
    texto = dados.get("texto")
    erros = {}
    if not isinstance(destinatario, str) or not re.fullmatch(r"[+()\d\s.-]+", destinatario):
        erros["destinatario"] = "Número inválido"
    else:
        numero = re.sub(r"\D", "", destinatario)
        if not numero.startswith("55") or len(numero) not in (12, 13):
            erros["destinatario"] = "Número inválido"
    if not isinstance(texto, str) or not texto.strip():
        erros["texto"] = "Texto inválido"
    elif len(texto) > 2000:
        erros["texto"] = "Texto muito longo"
    if erros:
        return {"ok": False, "erros": erros}

    url = os.getenv("EVOLUTION_API_URL", "").rstrip("/")
    instancia = os.getenv("EVOLUTION_INSTANCE", "").strip()
    chave = os.getenv("EVOLUTION_API_KEY", "")
    try:
        timeout = float(os.getenv("EVOLUTION_TIMEOUT", "10"))
    except ValueError:
        timeout = 0
    if not url.startswith(("http://", "https://")) or not instancia or not chave or timeout <= 0:
        registro.error("envio WhatsApp não configurado")
        return {"ok": False, "erros": {"envio": "Não foi possível enviar a mensagem"}}

    try:
        resposta = requests.post(
            f"{url}/message/sendText/{quote(instancia, safe='')}",
            headers={"apikey": chave},
            json={"number": numero, "text": texto},
            timeout=timeout,
        )
        resposta.raise_for_status()
        conteudo = resposta.json()
        chave_resposta = conteudo.get("key") if isinstance(conteudo, dict) else None
        mensagem_id = chave_resposta.get("id") if isinstance(chave_resposta, dict) else None
        if not isinstance(mensagem_id, str) or not mensagem_id.strip():
            registro.error("resposta inesperada no envio WhatsApp")
            return {"ok": False, "erros": {"envio": "Não foi possível enviar a mensagem"}}
        return {"ok": True, "mensagemId": mensagem_id, "status": "aceita_pelo_provedor"}
    except requests.Timeout:
        registro.warning("timeout no envio WhatsApp")
    except requests.HTTPError as erro:
        registro.warning("erro HTTP no envio WhatsApp: %s", erro.response.status_code if erro.response is not None else "desconhecido")
    except (requests.RequestException, ValueError):
        registro.warning("falha de comunicação ou resposta inválida no envio WhatsApp")
    return {"ok": False, "erros": {"envio": "Não foi possível enviar a mensagem"}}


def receber_mensagem_whatsapp(dados, conexao=None):
    """Registra uma mensagem uma única vez por instância e ID do provedor."""
    erros = {}
    dados = dados if isinstance(dados, dict) else {}
    for campo in ("mensagemId", "instancia", "whatsappId", "texto"):
        if not isinstance(dados.get(campo), str) or not dados[campo].strip():
            if campo == "mensagemId":
                erros[campo] = "Identificador inválido"
            else:
                erros[campo] = "Valor inválido"
    if dados.get("tipo") != "texto":
        erros["tipo"] = "Tipo inválido"
    if isinstance(dados.get("texto"), str) and len(dados["texto"]) > 2000:
        erros["texto"] = "Texto muito longo"
    if erros:
        return {"ok": False, "erros": erros}

    propria = conexao is None
    if propria:
        conexao = conectar()
    try:
        with conexao.cursor() as cur:
            cur.execute(
                """
                INSERT INTO mensagens_whatsapp
                    (instancia, mensagem_id, whatsapp_id, tipo, texto)
                VALUES (%(instancia)s, %(mensagemId)s, %(whatsappId)s, %(tipo)s, %(texto)s)
                ON CONFLICT (instancia, mensagem_id) DO NOTHING
                RETURNING id
                """,
                dados,
            )
            nova = cur.fetchone() is not None
        if propria:
            conexao.commit()
        return {"ok": True, "mensagemId": dados["mensagemId"], "nova": nova}
    except Exception:
        if propria:
            conexao.rollback()
        raise
    finally:
        if propria:
            conexao.close()
