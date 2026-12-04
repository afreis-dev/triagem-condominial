import logging
import re
import unicodedata

try:
    from .conexao import conectar
except ImportError:
    from conexao import conectar

logger = logging.getLogger(__name__)

LIMIAR_SEMELHANCA = 0.4

STOPWORDS = {
    "a", "o", "as", "os",
    "um", "uma", "uns", "umas",
    "de", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas",
    "ao", "aos", "e", "ou",
    "para", "pra", "por", "com", "sem", "que",
}

BUSCAR_CORRECOES = """
    SELECT o.descricao, o.categoria, r.prioridade_final, r.motivo
      FROM registros_decisao r
      JOIN ocorrencias o ON o.id = r.ocorrencia_id
     WHERE r.tipo = 'prioridade_alterada'
       AND r.prioridade_final IS NOT NULL
       AND o.condominio_id = %s
     ORDER BY r.data_hora DESC, r.id DESC
"""


def _palavras(texto):
    """Conjunto de palavras significativas do texto, sem acento, pontuação ou palavras vazias."""
    if not isinstance(texto, str):
        return set()
    decomposto = unicodedata.normalize("NFKD", texto.lower())
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return {p for p in re.sub(r"[^a-z0-9]+", " ", sem_acento).split() if p not in STOPWORDS}


def semelhanca(texto_a, texto_b):
    """Fração de palavras em comum (Jaccard) entre dois textos, de 0.0 a 1.0."""
    a, b = _palavras(texto_a), _palavras(texto_b)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def buscar_correcoes(condominio_id, conexao=None):
    """Lê as correções de prioridade do condomínio, sem nome, apartamento ou celular."""
    if condominio_id is None:
        return []
    proprio = conexao is None
    conn = conectar() if proprio else conexao
    try:
        with conn.cursor() as cur:
            cur.execute(BUSCAR_CORRECOES, (condominio_id,))
            return [
                {
                    "descricao": descricao,
                    "categoria": categoria,
                    "prioridade_final": prioridade_final,
                    "motivo": motivo,
                }
                for descricao, categoria, prioridade_final, motivo in cur.fetchall()
            ]
    finally:
        if proprio:
            conn.close()


def _correcoes_do_condominio(condominio_id, conexao):
    """Lê as correções protegendo a transação: se a consulta falhar, desfaz só esta etapa."""
    if conexao is None:
        try:
            return buscar_correcoes(condominio_id, None)
        except Exception:
            logger.warning("falha ao buscar correções do condomínio %s", condominio_id, exc_info=True)
            return []
    with conexao.cursor() as cur:
        cur.execute("SAVEPOINT aprendizado")
        try:
            correcoes = buscar_correcoes(condominio_id, conexao)
        except Exception:
            cur.execute("ROLLBACK TO SAVEPOINT aprendizado")
            logger.warning("falha ao buscar correções do condomínio %s", condominio_id, exc_info=True)
            return []
        cur.execute("RELEASE SAVEPOINT aprendizado")
        return correcoes


def correcao_parecida(texto, categoria, correcoes, limiar=LIMIAR_SEMELHANCA):
    """Escolhe a correção mais parecida (mesma categoria e texto semelhante), ou None."""
    melhor, melhor_score = None, 0.0
    for correcao in correcoes:
        if categoria is not None and correcao.get("categoria") != categoria:
            continue
        score = semelhanca(texto, correcao.get("descricao"))
        if score >= limiar and score > melhor_score:
            melhor, melhor_score = correcao, score
    return melhor


def ajustar_por_aprendizado(texto, resultado, condominio_id, conexao=None):
    """Ajusta a prioridade sugerida com base nas correções parecidas do condomínio."""
    if condominio_id is None:
        return resultado
    correcoes = _correcoes_do_condominio(condominio_id, conexao)
    parecida = correcao_parecida(texto, resultado.get("categoria"), correcoes)
    if parecida and parecida["prioridade_final"] != resultado.get("prioridade"):
        resultado["prioridade"] = parecida["prioridade_final"]
        resultado["motivo"] = (
            f"prioridade {parecida['prioridade_final']} pelo histórico de correções do condomínio"
        )
    return resultado
