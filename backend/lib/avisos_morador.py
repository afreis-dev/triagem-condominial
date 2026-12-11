"""Fila de avisos ao morador, independente da decisão do síndico e do envio H23."""

import logging

from .notificacoes import _numero
from .whatsapp import enviar_mensagem_whatsapp


registro = logging.getLogger(__name__)
TENTATIVAS = 3

BUSCAR = """
    SELECT o.celular, o.protocolo, d.responsavel, d.nota
      FROM ocorrencias o
      JOIN registros_decisao d ON d.id = %s AND d.ocorrencia_id = o.id
     WHERE o.id = %s
"""
INSERIR = """
    INSERT INTO avisos_morador (ocorrencia_id, registro_id, tipo, celular, mensagem)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (ocorrencia_id, tipo) DO NOTHING
"""
RESERVAR = """
    UPDATE avisos_morador
       SET tentativas = tentativas + 1,
           enviar_apos = now() + (tentativas + 1) * interval '1 minute'
     WHERE id = (
         SELECT id FROM avisos_morador
          WHERE status = 'pendente' AND enviar_apos <= now()
          ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED
     )
    RETURNING id, celular, mensagem, tentativas
"""


def _mensagem(tipo, protocolo, papel, nota):
    if tipo == "assumido":
        responsavel = {"zelador": "pelo zelador", "portaria": "pela portaria"}.get(papel, "pelo síndico")
        return f"Seu chamado {protocolo} foi assumido {responsavel}. Eu te aviso quando for resolvido."
    detalhe = " ".join((nota or "").split())
    detalhe = f" {detalhe.rstrip('.')}." if detalhe else ""
    return f"Seu chamado {protocolo} foi resolvido.{detalhe} Se o problema voltar, é só me contar."


def avisar_morador(conexao, ocorrencia_id, registro_id, tipo):
    """Enfileira sem impedir a mudança do chamado se o aviso falhar."""
    if tipo not in ("assumido", "resolvido"):
        raise ValueError("Tipo de aviso inválido")
    with conexao.cursor() as cur:
        cur.execute("SAVEPOINT avisar_morador")
        try:
            cur.execute(BUSCAR, (registro_id, ocorrencia_id))
            linha = cur.fetchone()
            if linha:
                celular, protocolo, papel, nota = linha
                numero = _numero(celular)
                if numero:
                    cur.execute(INSERIR, (ocorrencia_id, registro_id, tipo, numero,
                                         _mensagem(tipo, protocolo, papel, nota)))
        except Exception:
            cur.execute("ROLLBACK TO SAVEPOINT avisar_morador")
            registro.exception("falha ao enfileirar aviso ao morador da ocorrência %s", ocorrencia_id)
        cur.execute("RELEASE SAVEPOINT avisar_morador")


def enviar_proximo_aviso(conexao):
    """Tenta um aviso pendente. Aceite do provedor não comprova entrega no aparelho."""
    with conexao, conexao.cursor() as cur:
        cur.execute(RESERVAR)
        aviso = cur.fetchone()
    if aviso is None:
        return False
    aviso_id, numero, mensagem, tentativas = aviso
    try:
        resultado = enviar_mensagem_whatsapp({"destinatario": numero, "texto": mensagem})
        ok = resultado.get("ok") is True
    except Exception:
        registro.exception("falha ao enviar aviso ao morador %s", aviso_id)
        ok = False
    status = "enviada" if ok else ("falhou" if tentativas >= TENTATIVAS else "pendente")
    with conexao, conexao.cursor() as cur:
        cur.execute("UPDATE avisos_morador SET status = %s, ultimo_erro = %s WHERE id = %s AND status = 'pendente'",
                    (status, None if ok else "Não foi possível enviar a mensagem", aviso_id))
    registro.info("aviso ao morador %s: %s", aviso_id, status)
    return True
