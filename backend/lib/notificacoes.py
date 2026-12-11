import logging
import os
import re

from psycopg2.extras import RealDictCursor

from .conexao import conectar
from .alerta_urgencia import montar_alerta_urgencia
from .dominio import inteiro, texto
from .registrar_decisao import registrar_decisao
from .whatsapp import enviar_mensagem_whatsapp

registro = logging.getLogger(__name__)

DECISOES = {"ocorrencia_delegada": "acao", "aprovacao_lote": "aprovacao_lote", "nova_urgencia": "entrada"}
ESPERA = {"ocorrencia_delegada": 0, "aprovacao_lote": 30, "nova_urgencia": 0}
TENTATIVAS = 3
HISTORICO = {
    "enviada": ("aviso_enviado", "Enviado pelo WhatsApp para {nome} ({papel})"),
    "falhou": ("aviso_falhou", "Não foi possível avisar {nome} ({papel}) pelo WhatsApp"),
}

ULTIMA_DECISAO = """
    SELECT id, tipo, responsavel FROM registros_decisao
     WHERE ocorrencia_id = o.id AND tipo IN ('acao', 'aprovacao_lote', 'desfazer_aprovacao_lote')
     ORDER BY data_hora DESC, id DESC LIMIT 1
"""

BUSCAR_DECISAO = f"""
    SELECT o.status, d.id, d.tipo, r.id
      FROM ocorrencias o
      LEFT JOIN LATERAL ({ULTIMA_DECISAO}) d ON TRUE
      LEFT JOIN responsaveis r
        ON r.id = %(destinatario)s AND r.condominio_id = o.condominio_id AND r.papel = d.responsavel
     WHERE o.id = %(ocorrencia)s
"""

BUSCAR_RESPONSAVEL = """
    SELECT r.id FROM responsaveis r
      JOIN ocorrencias o ON o.condominio_id = r.condominio_id
     WHERE o.id = %s AND r.papel = %s
"""

BUSCAR_URGENCIA = """
    SELECT o.status, o.prioridade, d.id, c.sindico_id
      FROM ocorrencias o
      JOIN condominios c ON c.id = o.condominio_id
      LEFT JOIN registros_decisao d ON d.ocorrencia_id = o.id
        AND d.tipo = 'entrada' AND d.prioridade_sugerida = 'urgente'
     WHERE o.id = %(ocorrencia)s
"""

GUARDAR = """
    INSERT INTO notificacoes (tipo, ocorrencia_id, registro_id, responsavel_id, enviar_apos)
    VALUES (%(tipo)s, %(ocorrencia)s, %(registro)s, %(destinatario)s, now() + %(espera)s * interval '1 second')
    ON CONFLICT (registro_id) DO UPDATE SET registro_id = EXCLUDED.registro_id
    RETURNING id, status
"""

RESERVAR = """
    UPDATE notificacoes
       SET tentativas = tentativas + 1, enviar_apos = now() + (tentativas + 1) * interval '1 minute'
     WHERE id = (
         SELECT n.id FROM notificacoes n
           JOIN ocorrencias o ON o.id = n.ocorrencia_id
          WHERE n.status = 'pendente' AND n.tipo = ANY(%s) AND n.enviar_apos <= now()
          ORDER BY (o.prioridade = 'urgente') DESC NULLS LAST, n.id
          LIMIT 1 FOR UPDATE OF n SKIP LOCKED
     )
    RETURNING id, responsavel_id, tentativas
"""

BUSCAR_AVISO = f"""
    SELECT o.id AS ocorrencia_id, o.local, o.descricao, o.protocolo, c.nome AS condominio, s.nome AS sindico,
           r.id AS responsavel_id, r.papel, r.nome, r.celular, r.celular_apresentado,
           n.criada_em < now() - interval '1 day' AS vencido
      FROM notificacoes n
      JOIN ocorrencias o ON o.id = n.ocorrencia_id
      JOIN condominios c ON c.id = o.condominio_id
      JOIN sindicos s ON s.id = c.sindico_id
      JOIN responsaveis r ON r.id = n.responsavel_id
      JOIN LATERAL ({ULTIMA_DECISAO}) d ON d.id = n.registro_id
     WHERE n.id = %s AND n.status = 'pendente' AND o.status = 'em_andamento'
"""

BUSCAR_ALERTA = """
    SELECT o.id AS ocorrencia_id, o.descricao, c.nome AS condominio,
           s.nome, s.celular, n.criada_em < now() - interval '1 day' AS vencido
      FROM notificacoes n
      JOIN ocorrencias o ON o.id = n.ocorrencia_id
      JOIN condominios c ON c.id = o.condominio_id
      JOIN sindicos s ON s.id = c.sindico_id
      JOIN registros_decisao d ON d.id = n.registro_id
        AND d.tipo = 'entrada' AND d.prioridade_sugerida = 'urgente'
     WHERE n.id = %s AND n.tipo = 'nova_urgencia' AND n.status = 'pendente'
       AND o.status <> 'concluida' AND o.prioridade = 'urgente'
"""


def _guardar(conexao, valores):
    """Confere a decisão e o destinatário no banco e insere o aviso."""
    with conexao.cursor() as cur:
        if valores["tipo"] == "nova_urgencia":
            cur.execute(BUSCAR_URGENCIA, valores)
            status, prioridade, registro_id, sindico_id = cur.fetchone() or (None,) * 4
            if status is None:
                return {"ok": False, "erros": {"ocorrenciaId": "Ocorrência não encontrada"}}
            if status == "concluida" or prioridade != "urgente" or registro_id is None:
                return {"ok": False, "erros": {"ocorrenciaId": "Nenhuma urgência para avisar"}}
            if sindico_id is None:
                return {"ok": False, "erros": {"destinatarioId": "Síndico não encontrado"}}
            cur.execute(GUARDAR, {**valores, "registro": registro_id, "espera": 0})
            notificacao_id, status = cur.fetchone()
            return {"ok": True, "notificacaoId": notificacao_id, "status": status}
        cur.execute(BUSCAR_DECISAO, valores)
        status, registro_id, tipo, destinatario = cur.fetchone() or (None,) * 4
        if status is None:
            return {"ok": False, "erros": {"ocorrenciaId": "Ocorrência não encontrada"}}
        if status != "em_andamento" or tipo != DECISOES[valores["tipo"]]:
            return {"ok": False, "erros": {"ocorrenciaId": "Nenhuma decisão para avisar"}}
        if destinatario is None:
            return {"ok": False, "erros": {"destinatarioId": "Destinatário não encontrado"}}
        cur.execute(GUARDAR, {**valores, "registro": registro_id, "espera": ESPERA[valores["tipo"]]})
        notificacao_id, status = cur.fetchone()
    return {"ok": True, "notificacaoId": notificacao_id, "status": status}


def enfileirar_notificacao(dados, conexao=None):
    """Guarda o aviso de uma decisão do síndico, sem enviar. A mesma decisão nunca gera dois avisos."""
    dados = dados if isinstance(dados, dict) else {}
    valores = {
        "tipo": texto(dados.get("tipo")),
        "ocorrencia": inteiro(dados.get("ocorrenciaId")),
        "destinatario": inteiro(dados.get("destinatarioId")),
    }
    erros = {}
    if valores["tipo"] not in DECISOES:
        erros["tipo"] = "Tipo de notificação inválido"
    if valores["ocorrencia"] is None:
        erros["ocorrenciaId"] = "Ocorrência não encontrada"
    if valores["tipo"] != "nova_urgencia" and valores["destinatario"] is None:
        erros["destinatarioId"] = "Destinatário não encontrado"
    if erros:
        return {"ok": False, "erros": erros}
    proprio = conexao is None
    if proprio:
        conexao = conectar()
    try:
        resultado = _guardar(conexao, valores)
        if proprio:
            conexao.commit()
        return resultado
    except Exception:
        if proprio:
            conexao.rollback()
        raise
    finally:
        if proprio:
            conexao.close()


def avisar_responsavel(conexao, tipo, ocorrencia_id, papel):
    """Enfileira o aviso ao responsável na mesma transação da decisão. Se falhar, a decisão continua valendo."""
    if papel not in ("zelador", "portaria"):
        return
    with conexao.cursor() as cur:
        cur.execute("SAVEPOINT avisar_responsavel")
        try:
            cur.execute(BUSCAR_RESPONSAVEL, (ocorrencia_id, papel))
            responsavel_id = (cur.fetchone() or (None,))[0]
            resultado = enfileirar_notificacao(
                {"tipo": tipo, "ocorrenciaId": ocorrencia_id, "destinatarioId": responsavel_id}, conexao=conexao,
            )
            if not resultado["ok"]:
                registro.warning("ocorrência %s sem aviso ao responsável: %s", ocorrencia_id, resultado["erros"])
        except Exception:
            cur.execute("ROLLBACK TO SAVEPOINT avisar_responsavel")
            registro.exception("falha ao enfileirar o aviso da ocorrência %s", ocorrencia_id)
        cur.execute("RELEASE SAVEPOINT avisar_responsavel")


def avisar_urgencia(conexao, ocorrencia_id):
    """Guarda o alerta na mesma transação da classificação sem impedir a ocorrência se falhar."""
    with conexao.cursor() as cur:
        cur.execute("SAVEPOINT avisar_urgencia")
        try:
            resultado = enfileirar_notificacao(
                {"tipo": "nova_urgencia", "ocorrenciaId": ocorrencia_id}, conexao=conexao,
            )
            if not resultado["ok"]:
                registro.warning("ocorrência %s sem alerta de urgência: %s", ocorrencia_id, resultado["erros"])
        except Exception:
            cur.execute("ROLLBACK TO SAVEPOINT avisar_urgencia")
            registro.exception("falha ao enfileirar o alerta da ocorrência %s", ocorrencia_id)
        cur.execute("RELEASE SAVEPOINT avisar_urgencia")


def _numero(celular):
    """Devolve o celular só com dígitos e com o 55 do Brasil, ou None se ele for inválido ou de outro país."""
    celular = (celular or "").strip()
    digitos = re.sub(r"[^0-9]", "", celular)
    if not celular.startswith("+") and len(digitos) in (10, 11):
        digitos = f"55{digitos}"
    return digitos if re.fullmatch(r"55[0-9]{10,11}", digitos) else None


def _linha(valor, limite):
    """Deixa o texto em uma linha só e corta no limite."""
    valor = " ".join((valor or "").split())
    return valor if len(valor) <= limite else f"{valor[:limite - 3].rstrip()}..."


def _apresentacao(aviso):
    """Monta a mensagem que diz de qual condomínio e de qual síndico é o número."""
    return "\n".join((
        f"Olá, {_linha(aviso['nome'], 200)}! Por este número você recebe os avisos das ocorrências passadas para você.",
        f"Condomínio: {_linha(aviso['condominio'], 200)}",
        f"Síndico: {_linha(aviso['sindico'], 200)}",
    ))


def _mensagem(aviso):
    """Monta o aviso com o condomínio, o local, a descrição e o protocolo."""
    return "\n".join((
        f"Condomínio: {_linha(aviso['condominio'], 200)}",
        f"Local: {_linha(aviso['local'], 200) or 'Não informado'}",
        f"Descrição: {_linha(aviso['descricao'], 1500)}",
        f"Protocolo: {aviso['protocolo']}",
    ))


def _enviar(numero, mensagem):
    """Envia a mensagem e devolve o erro, ou None se o WhatsApp aceitou."""
    resultado = enviar_mensagem_whatsapp({"destinatario": numero, "texto": mensagem})
    return None if resultado["ok"] else "; ".join(resultado["erros"].values())


def _entregar(cur, aviso, tentativas):
    """Envia a apresentação, se o número ainda não a recebeu, e o aviso. Devolve o novo status e o erro."""
    numero = _numero(aviso["celular"])
    if numero is None:
        return "falhou", "Celular inválido"
    if aviso["vencido"] or tentativas > TENTATIVAS:
        return "falhou", "Prazo de envio esgotado"
    erro = None
    if aviso["celular_apresentado"] != numero:
        erro = _enviar(numero, _apresentacao(aviso))
        if erro is None:
            cur.execute(
                "UPDATE responsaveis SET celular_apresentado = %s WHERE id = %s", (numero, aviso["responsavel_id"]),
            )
    erro = erro or _enviar(numero, _mensagem(aviso))
    if erro is None:
        return "enviada", None
    return ("falhou" if tentativas == TENTATIVAS else "pendente"), erro


def _entregar_urgencia(aviso, tentativas):
    numero = _numero(aviso["celular"])
    if numero is None:
        return "falhou", "Celular do síndico inválido"
    url_app = os.getenv("APP_URL", "").strip()
    if not url_app:
        return "falhou", "URL do app não configurada"
    if aviso["vencido"] or tentativas > TENTATIVAS:
        return "falhou", "Prazo de envio esgotado"
    texto = montar_alerta_urgencia(aviso["condominio"], aviso["descricao"], aviso["ocorrencia_id"], url_app)
    erro = _enviar(numero, texto)
    if erro is None:
        return "enviada", None
    return ("falhou" if tentativas == TENTATIVAS else "pendente"), erro


def _registrar_historico(conexao, cur, status, aviso, responsavel_id):
    """Põe o aviso no histórico num savepoint, para uma falha ali não desfazer o envio já gravado."""
    tipo, nota = HISTORICO[status]
    if responsavel_id is None:
        nota = "Alerta de urgência enviado ao síndico" if status == "enviada" else "Não foi possível alertar o síndico pelo WhatsApp"
    else:
        nota = nota.format(**aviso)
    cur.execute("SAVEPOINT historico_do_aviso")
    try:
        resultado = registrar_decisao(
            {"tipo": tipo, "ocorrenciaId": aviso["ocorrencia_id"], "quemDecidiu": "sistema",
             "responsavel": "sindico" if responsavel_id is None else aviso["papel"], "nota": nota},
            conexao=conexao,
        )
        if not resultado["ok"]:
            registro.error(
                "histórico do aviso da ocorrência %s recusado: %s", aviso["ocorrencia_id"], resultado["erros"],
            )
    except Exception:
        cur.execute("ROLLBACK TO SAVEPOINT historico_do_aviso")
        registro.exception("falha ao registrar no histórico o aviso da ocorrência %s", aviso["ocorrencia_id"])
    cur.execute("RELEASE SAVEPOINT historico_do_aviso")


def enviar_proxima(conexao):
    """Tenta entregar o próximo aviso pendente, com as urgências na frente. Devolve False se não houver nenhum."""
    with conexao, conexao.cursor() as cur:
        cur.execute(RESERVAR, (list(DECISOES),))
        reserva = cur.fetchone()
    if reserva is None:
        return False
    notificacao_id, responsavel_id, tentativas = reserva
    with conexao, conexao.cursor(cursor_factory=RealDictCursor) as cur:
        if responsavel_id is None:
            cur.execute(BUSCAR_ALERTA, (notificacao_id,))
        else:
            cur.execute("SELECT 1 FROM responsaveis WHERE id = %s FOR NO KEY UPDATE", (responsavel_id,))
            cur.execute(BUSCAR_AVISO, (notificacao_id,))
        aviso = cur.fetchone()
        if aviso is None:
            status, erro = "cancelada", None
        elif responsavel_id is None:
            status, erro = _entregar_urgencia(aviso, tentativas)
        else:
            status, erro = _entregar(cur, aviso, tentativas)
        cur.execute(
            "UPDATE notificacoes SET status = %s, ultimo_erro = COALESCE(%s, ultimo_erro) "
            "WHERE id = %s AND status = 'pendente'",
            (status, erro, notificacao_id),
        )
        if status in HISTORICO:
            _registrar_historico(conexao, cur, status, aviso, responsavel_id)
    registro.info("aviso %s: %s", notificacao_id, status)
    return True
