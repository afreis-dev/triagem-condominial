from .conexao import conectar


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
