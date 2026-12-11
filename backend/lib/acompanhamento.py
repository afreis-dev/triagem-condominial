"""Consulta de chamados abertos pelo celular identificado no WhatsApp."""

from .conexao import conectar
from .ocorrencias_chat import _telefone_do_whatsapp


BUSCAR_BASE = """
    SELECT o.id, o.protocolo, o.status, o.criada_em,
           ultima.acao, ultima.responsavel, ultima.data_hora
      FROM ocorrencias o
      LEFT JOIN LATERAL (
          SELECT CASE WHEN d.tipo = 'aprovacao_lote' THEN 'delegar' ELSE d.acao END AS acao,
                 d.responsavel, d.data_hora
            FROM registros_decisao d
           WHERE d.ocorrencia_id = o.id
             AND d.tipo IN ('acao', 'aprovacao_lote')
           ORDER BY d.data_hora DESC, d.id DESC LIMIT 1
      ) ultima ON TRUE
     WHERE o.celular = %s AND o.status IN ('nova', 'em_andamento')
"""
BUSCAR = BUSCAR_BASE + " ORDER BY o.criada_em DESC, o.id DESC LIMIT 5"
BUSCAR_PROTOCOLO = BUSCAR_BASE + " AND o.protocolo = %s LIMIT 1"


def buscar_chamados(whatsapp_id, conexao=None, protocolo=None):
    """Lista cinco chamados ou consulta um protocolo aberto do mesmo telefone."""
    celular = _telefone_do_whatsapp(whatsapp_id)
    if celular is None:
        return []
    proprio = conexao is None
    if proprio:
        conexao = conectar()
    try:
        with conexao.cursor() as cur:
            if protocolo:
                cur.execute(BUSCAR_PROTOCOLO, (celular, protocolo))
            else:
                cur.execute(BUSCAR, (celular,))
            linhas = cur.fetchall()
        return [
            {"id": oid, "protocolo": protocolo, "status": status,
             "criadaEm": criada_em, "acao": acao, "responsavel": responsavel,
             "decididaEm": decidida_em}
            for oid, protocolo, status, criada_em, acao, responsavel, decidida_em in linhas
        ]
    finally:
        if proprio:
            conexao.close()
