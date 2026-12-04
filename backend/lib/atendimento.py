try:
    from .conexao import conectar
    from .chatbot import processar_mensagem
    from .conversas import carregar_conversa, salvar_conversa
    from .ocorrencias_chat import criar_ocorrencia_por_chat, resolver_condominio
except ImportError:
    from conexao import conectar
    from chatbot import processar_mensagem
    from conversas import carregar_conversa, salvar_conversa
    from ocorrencias_chat import criar_ocorrencia_por_chat, resolver_condominio


def atender(mensagem, conexao=None, enviar=None):
    """Conduz a conversa do morador: carrega o estado, processa, salva e envia as respostas."""
    proprio = conexao is None
    if proprio:
        conexao = conectar()
    instancia = mensagem.get("instancia")
    whatsapp_id = mensagem.get("whatsappId")
    try:
        estado = carregar_conversa(instancia, whatsapp_id, conexao)
        resultado = processar_mensagem(
            mensagem,
            estado,
            abrir_chamado=lambda dados: criar_ocorrencia_por_chat(dados, conexao),
            resolver_condominio=lambda referencia: resolver_condominio(referencia, conexao),
        )
        salvar_conversa(instancia, whatsapp_id, resultado["conversa"], conexao)
        if enviar is not None:
            for resposta in resultado["respostas"]:
                enviar({"destinatario": whatsapp_id, "texto": resposta["texto"]})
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
