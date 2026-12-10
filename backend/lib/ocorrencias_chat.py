import difflib
import logging
import re

try:
    from .salvar_ocorrencia import salvar_ocorrencia
    from .conexao import conectar
    from .classificar import normalizar
except ImportError:
    from salvar_ocorrencia import salvar_ocorrencia
    from conexao import conectar
    from classificar import normalizar

logger = logging.getLogger(__name__)

LISTAR_CONDOMINIOS = "SELECT id, nome, bairro FROM condominios"
LIMIAR_NOME = 0.6
MAX_SUGESTOES = 3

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


def _listar_condominios(conexao):
    """Lê id, nome e bairro de todos os condomínios."""
    with conexao.cursor() as cur:
        cur.execute(LISTAR_CONDOMINIOS)
        return cur.fetchall()


def _condominios(conexao):
    """Lê os condomínios protegendo a transação; devolve lista vazia se a consulta falhar."""
    if conexao is None:
        conn = conectar()
        try:
            return _listar_condominios(conn)
        except Exception:
            logger.warning("falha ao listar condomínios", exc_info=True)
            return []
        finally:
            conn.close()
    with conexao.cursor() as cur:
        cur.execute("SAVEPOINT buscar_condominio")
        try:
            linhas = _listar_condominios(conexao)
        except Exception:
            cur.execute("ROLLBACK TO SAVEPOINT buscar_condominio")
            logger.warning("falha ao listar condomínios", exc_info=True)
            return []
        cur.execute("RELEASE SAVEPOINT buscar_condominio")
        return linhas


def _sugerir_por_nome(referencia, conexao):
    """Até três condomínios mais parecidos com o nome; nunca devolve a lista toda."""
    alvo = normalizar(referencia)
    if not alvo:
        return []
    ranqueado = []
    for cid, nome, bairro in _condominios(conexao):
        nome_norm = normalizar(nome)
        escore = difflib.SequenceMatcher(None, alvo, nome_norm).ratio()
        if alvo in nome_norm:
            escore = max(escore, 0.9)
        if escore >= LIMIAR_NOME:
            ranqueado.append((escore, {"id": cid, "nome": nome, "endereco": bairro}))
    ranqueado.sort(key=lambda item: item[0], reverse=True)
    return [sugestao for _, sugestao in ranqueado[:MAX_SUGESTOES]]


def buscar_condominio(referencia, conexao=None):
    """Acha o condomínio pelo código (exato) ou sugere pelos nomes mais parecidos."""
    ref = (referencia or "").strip()
    if not ref:
        return {"id": None, "sugestoes": []}
    exato = resolver_condominio(ref, conexao)
    if exato is not None:
        return {"id": exato, "sugestoes": []}
    return {"id": None, "sugestoes": _sugerir_por_nome(ref, conexao)}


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
