def sugerir_palavra_risco(conn, condominio_id, palavra, sindico_id):
    palavra_limpa = (palavra or "").strip().lower()
    if not palavra_limpa:
        return {"ok": False, "erros": {"palavra": "Informe a palavra"}}
    with conn.cursor() as cur:
        # Se já existe (pendente ou aprovada), devolve o id existente
        cur.execute(
            "SELECT id, status FROM palavras_risco_sugeridas WHERE condominio_id = %s AND palavra = %s",
            (condominio_id, palavra_limpa),
        )
        existente = cur.fetchone()
        if existente:
            return {"ok": True, "nova": False, "id": existente[0], "palavra": palavra_limpa, "status": existente[1]}
        cur.execute(
            "INSERT INTO palavras_risco_sugeridas (condominio_id, palavra, status, sugerida_por) VALUES (%s, %s, %s, %s) RETURNING id",
            (condominio_id, palavra_limpa, "pendente", sindico_id),
        )
        linha = cur.fetchone()
    conn.commit()
    return {"ok": True, "nova": True, "id": linha[0], "palavra": palavra_limpa, "status": "pendente"}

def aprovar_palavra_sugerida(conn, sugestao_id, condominio_id):
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE palavras_risco_sugeridas SET status=%s WHERE id=%s AND condominio_id=%s AND status=%s RETURNING palavra",
            ("aprovada", sugestao_id, condominio_id, "pendente"),
        )
        linha = cur.fetchone()
        if linha is None:
            return {"ok": False, "erros": {"id": "Sugestao nao encontrada ou ja decidida"}}
    conn.commit()
    return {"ok": True, "palavra": linha[0]}

def listar_sugeridas(conn, condominio_id):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, palavra, status, criada_em FROM palavras_risco_sugeridas WHERE condominio_id=%s ORDER BY criada_em DESC",
            (condominio_id,),
        )
        return [{"id": r[0], "palavra": r[1], "status": r[2], "criadaEm": r[3].isoformat() if r[3] else None} for r in cur.fetchall()]

def palavras_aprovadas_por_condominio(conn, condominio_id):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT palavra FROM palavras_risco_sugeridas WHERE condominio_id=%s AND status=%s",
            (condominio_id, "aprovada"),
        )
        return [r[0] for r in cur.fetchall()]
