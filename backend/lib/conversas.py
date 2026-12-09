from psycopg2.extras import Json

try:
    from .conexao import conectar
except ImportError:
    from conexao import conectar

CARREGAR = "SELECT estado FROM conversas WHERE instancia = %s AND whatsapp_id = %s"
SALVAR = """
    INSERT INTO conversas (instancia, whatsapp_id, estado)
    VALUES (%s, %s, %s)
    ON CONFLICT (instancia, whatsapp_id)
    DO UPDATE SET estado = EXCLUDED.estado, atualizado_em = now()
"""


def carregar_conversa(instancia, whatsapp_id, conexao):
    """Lê o estado salvo da conversa do morador, ou None se não houver."""
    with conexao.cursor() as cur:
        cur.execute(CARREGAR, (instancia, whatsapp_id))
        linha = cur.fetchone()
        return linha[0] if linha else None


def salvar_conversa(instancia, whatsapp_id, estado, conexao):
    """Guarda o estado da conversa, criando ou atualizando o registro do morador."""
    with conexao.cursor() as cur:
        cur.execute(SALVAR, (instancia, whatsapp_id, Json(estado)))
