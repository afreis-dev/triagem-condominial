import logging
import re

try:
    from .salvar_ocorrencia import salvar_ocorrencia
    from .conexao import conectar
except ImportError:
    from salvar_ocorrencia import salvar_ocorrencia
    from conexao import conectar

logger = logging.getLogger(__name__)

ERRO_SEM_TELEFONE = "Não consegui identificar seu telefone pelo WhatsApp. Tente de novo ou fale com o síndico."

BUSCAR_CONDOMINIO = "SELECT id FROM condominios WHERE identificador = %s"


def _telefone_do_whatsapp(whatsapp_id):
    """Extrai um celular de 10-11 dígitos do whatsappId, tirando o 55 do Brasil."""
    digitos = re.sub(r"\D", "", whatsapp_id or "")
    if digitos.startswith("55") and len(digitos) in (12, 13):
        digitos = digitos[2:]
    return digitos if len(digitos) in (10, 11) else None


def _buscar_condominio(identificador, conexao):
    """Devolve o id do condomínio pelo identificador, ou None."""
    with conexao.cursor() as cur:
        cur.execute(BUSCAR_CONDOMINIO, (identificador,))
        linha = cur.fetchone()
        return linha[0] if linha else None


def resolver_condominio(identificador, conexao=None):
    """Acha o id do condomínio pelo identificador; protege a transação e loga se a consulta falhar."""
    if not identificador:
        return None
    if conexao is None:
        conn = conectar()
        try:
            return _buscar_condominio(identificador, conn)
        except Exception:
            logger.warning("falha ao resolver condomínio %r", identificador, exc_info=True)
            return None
        finally:
            conn.close()
    with conexao.cursor() as cur:
        cur.execute("SAVEPOINT resolver_condominio")
        try:
            condominio_id = _buscar_condominio(identificador, conexao)
        except Exception:
            cur.execute("ROLLBACK TO SAVEPOINT resolver_condominio")
            logger.warning("falha ao resolver condomínio %r", identificador, exc_info=True)
            return None
        cur.execute("RELEASE SAVEPOINT resolver_condominio")
        return condominio_id


def criar_ocorrencia_por_chat(dados, conexao=None):
    """Abre o chamado reusando salvar_ocorrencia; não confirma, quem chama fecha a transação."""
    celular = _telefone_do_whatsapp(dados.get("whatsappId"))
    if celular is None:
        return {"ok": False, "erros": {"celular": ERRO_SEM_TELEFONE}}
    ocorrencia = {
        "condominioId": dados.get("condominioId"),
        "origem": dados.get("origem", "morador"),
        "descricao": dados.get("descricao"),
        "local": dados.get("local"),
        "celular": celular,
        "nome": dados.get("nome"),
    }
    return salvar_ocorrencia(ocorrencia, conexao=conexao, confirmar=False)
