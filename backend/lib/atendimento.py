try:
    from .conexao import conectar
    from .chatbot import processar_mensagem
    from .acompanhamento import buscar_chamados
    from .conversas import carregar_conversa, salvar_conversa
    from .ocorrencias_chat import criar_ocorrencia_por_chat, resolver_condominio
except ImportError:
    from conexao import conectar
    from chatbot import processar_mensagem
    from acompanhamento import buscar_chamados
    from conversas import carregar_conversa, salvar_conversa
    from ocorrencias_chat import criar_ocorrencia_por_chat, resolver_condominio


def atender(mensagem, conexao=None, enviar=None):
    """Conduz a conversa: grava chamado e conversa na mesma transação e só envia depois do commit."""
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
            consultar_chamados=lambda remetente, protocolo=None: buscar_chamados(remetente, conexao, protocolo),
        )
        salvar_conversa(instancia, whatsapp_id, resultado["conversa"], conexao)
        conexao.commit()
    except Exception:
        conexao.rollback()
        raise
    finally:
        if proprio:
            conexao.close()
    if enviar is not None:
        for resposta in resultado["respostas"]:
            enviar({"destinatario": whatsapp_id, "texto": resposta["texto"]})
    return resultado
