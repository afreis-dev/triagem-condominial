def montar_alerta_urgencia(condominio, descricao, ocorrencia_id, url_app):
    """Monta o texto do alerta; o envio fica com o fluxo de notificações."""
    resumo = " ".join(descricao.split())
    if len(resumo) > 160:
        resumo = f"{resumo[:157].rstrip()}..."

    return "\n".join((
        "Alerta de urgência",
        f"Condomínio: {condominio}",
        f"Resumo: {resumo}",
        f"Abrir no app: {url_app.rstrip('/')}/ocorrencia/{ocorrencia_id}",
        "A decisão deve ser feita no app.",
    ))
