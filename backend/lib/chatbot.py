try:
    from .classificar import aplicarTravaDeRisco, normalizar
except ImportError:
    from classificar import aplicarTravaDeRisco, normalizar

INICIO = "inicio"
AGUARDANDO_CONDOMINIO = "aguardando_condominio"
CONFIRMAR_CONDOMINIO = "confirmar_condominio"
AGUARDANDO_DESCRICAO = "aguardando_descricao"
AGUARDANDO_CONFIRMACAO = "aguardando_confirmacao"
CONCLUIDO = "concluido"

TELEFONES_EMERGENCIA = (
    "Em emergência, ligue 192 (SAMU), 193 (Bombeiros) ou 190 (Polícia). "
    "O chatbot não substitui esse atendimento."
)
PERGUNTAR_CONDOMINIO = "Olá! De qual condomínio você é? Pode ser o nome ou o código."
CONDOMINIO_NAO_ENCONTRADO = "Não encontrei esse condomínio. Me diz o nome ou o código de outro jeito?"
PERGUNTAR_PROBLEMA = "Certo! Me conta o que está acontecendo."
OFERECER_NOVO = "Seu chamado anterior já foi registrado. Se precisar abrir outro, me conte o que está acontecendo."
FALHA_ABRIR = "Não consegui abrir o chamado agora. Pode tentar de novo em instantes?"

SIM = ("sim", "s", "isso", "1", "confirmo")
NAO = ("nao", "n", "2")
EXPLICAR = ("explicar ocorrencia", "explicar", "explicar melhor", "1")
ABRIR = ("abrir chamado", "abrir", "2")
TROCAR = ("trocar condominio", "trocar", "mudar condominio", "trocar de condominio")


def _texto(valor):
    """Monta uma resposta de texto no formato que o envio espera."""
    return {"tipo": "texto", "texto": valor}


def _emergencia(texto):
    """Diz se o texto tem palavra de risco, pela mesma trava da classificação."""
    return bool(aplicarTravaDeRisco(texto, {"travada": False}).get("travada"))


def _oferecer_opcoes():
    """Oferece explicar a ocorrência ou abrir o chamado com o que já veio."""
    return [_texto("O que você prefere?\n1. Explicar ocorrência\n2. Abrir chamado")]


def _pergunta_confirmacao(sugestao):
    """Monta a pergunta de confirmação do condomínio com o bairro, quando houver."""
    bairro = sugestao.get("endereco")
    onde = f", no bairro {bairro}" if bairro else ""
    return f"Você é do {sugestao['nome']}{onde}? Responda com Sim ou Não."


def _abrir(estado, mensagem, abrir_chamado):
    """Monta os dados e chama o cadastro; sem cadastro injetado, devolve protocolo None."""
    dados = {
        "condominioId": estado.get("condominio_id"),
        "instancia": mensagem.get("instancia"),
        "whatsappId": mensagem.get("whatsappId"),
        "mensagemId": mensagem.get("mensagemId"),
        "origem": "morador",
        "descricao": estado.get("descricao"),
        "local": estado.get("local"),
    }
    return abrir_chamado(dados) if abrir_chamado else {"ok": True, "protocolo": None}


def _confirmacao(resultado, prefixo):
    """Texto de confirmação com o protocolo, quando houver."""
    protocolo = resultado.get("protocolo")
    return _texto(f"{prefixo} Protocolo: {protocolo}." if protocolo else prefixo)


def _registrar(estado, mensagem, abrir_chamado, prefixo, antes=None):
    """Abre o chamado: em sucesso conclui e confirma; em falha mantém o estado e avisa."""
    resultado = _abrir(estado, mensagem, abrir_chamado)
    antes = antes or []
    if not resultado.get("ok"):
        return False, antes + [_texto(FALHA_ABRIR)]
    estado["nome"] = CONCLUIDO
    return True, antes + [_confirmacao(resultado, prefixo)]


def _resposta(estado, acao, respostas):
    """Formato de saída: estado atual, ação e mensagens a enviar."""
    return {"ok": True, "estado": estado["nome"], "acao": acao, "respostas": respostas, "conversa": estado}


def _perguntar_problema(estado, acao, socorro):
    """Condomínio em mãos: pede o relato do problema."""
    estado["nome"] = AGUARDANDO_DESCRICAO
    return _resposta(estado, acao, socorro + [_texto(PERGUNTAR_PROBLEMA)])


def _seguir_apos_descricao(estado, mensagem, abrir_chamado, socorro):
    """Com condomínio e descrição em mãos, abre na emergência ou oferece as opções."""
    if _emergencia(estado.get("descricao") or ""):
        sucesso, respostas = _registrar(
            estado, mensagem, abrir_chamado, "Registrei o chamado.", [_texto(TELEFONES_EMERGENCIA)]
        )
        return _resposta(estado, "abrir_emergencia" if sucesso else "falha_abrir", respostas)
    estado["nome"] = AGUARDANDO_CONFIRMACAO
    return _resposta(estado, "oferecer_opcoes", socorro + _oferecer_opcoes())


def processar_mensagem(mensagem, estado=None, abrir_chamado=None, buscar_condominio=None):
    """Decide a próxima ação da conversa e devolve as mensagens a enviar."""
    estado = dict(estado or {})
    mensagem_id = mensagem.get("mensagemId")
    texto = (mensagem.get("texto") or "").strip()

    if mensagem_id is not None and estado.get("ultima_mensagem_id") == mensagem_id:
        estado.setdefault("nome", INICIO)
        return _resposta(estado, "repetir", [])
    estado["ultima_mensagem_id"] = mensagem_id

    socorro = [_texto(TELEFONES_EMERGENCIA)] if _emergencia(texto) else []
    nome = estado.get("nome", INICIO)

    if estado.get("condominio_id") and normalizar(texto) in TROCAR:
        estado["condominio_id"] = None
        estado.pop("sugestoes", None)
        estado["nome"] = AGUARDANDO_CONDOMINIO
        return _resposta(estado, "perguntar_condominio", socorro + [_texto(PERGUNTAR_CONDOMINIO)])

    if nome == CONCLUIDO:
        estado = {"nome": INICIO, "condominio_id": estado.get("condominio_id"), "ultima_mensagem_id": mensagem_id}
        return _resposta(estado, "oferecer_novo", socorro + [_texto(OFERECER_NOVO)])

    if nome == INICIO:
        condominio_id = estado.get("condominio_id")
        estado = {"nome": INICIO, "condominio_id": condominio_id, "ultima_mensagem_id": mensagem_id}
        if condominio_id is None:
            estado["nome"] = AGUARDANDO_CONDOMINIO
            return _resposta(estado, "perguntar_condominio", socorro + [_texto(PERGUNTAR_CONDOMINIO)])
        estado["descricao"] = texto
        return _seguir_apos_descricao(estado, mensagem, abrir_chamado, socorro)

    if nome == AGUARDANDO_CONDOMINIO:
        achado = buscar_condominio(texto) if buscar_condominio is not None else {"id": None, "sugestoes": []}
        if achado.get("id"):
            estado["condominio_id"] = achado["id"]
            estado.pop("sugestoes", None)
            return _perguntar_problema(estado, "perguntar_problema", socorro)
        sugestoes = achado.get("sugestoes") or []
        if sugestoes:
            estado["sugestoes"] = sugestoes
            estado["nome"] = CONFIRMAR_CONDOMINIO
            return _resposta(estado, "confirmar_condominio", socorro + [_texto(_pergunta_confirmacao(sugestoes[0]))])
        return _resposta(estado, "condominio_nao_encontrado", socorro + [_texto(CONDOMINIO_NAO_ENCONTRADO)])

    if nome == CONFIRMAR_CONDOMINIO:
        escolha = normalizar(texto)
        sugestoes = estado.get("sugestoes") or []
        if escolha in SIM and sugestoes:
            estado["condominio_id"] = sugestoes[0]["id"]
            estado.pop("sugestoes", None)
            return _perguntar_problema(estado, "perguntar_problema", socorro)
        if escolha in NAO:
            resto = sugestoes[1:]
            if resto:
                estado["sugestoes"] = resto
                return _resposta(estado, "confirmar_condominio", socorro + [_texto(_pergunta_confirmacao(resto[0]))])
            estado.pop("sugestoes", None)
            estado["nome"] = AGUARDANDO_CONDOMINIO
            return _resposta(estado, "condominio_nao_encontrado", socorro + [_texto(CONDOMINIO_NAO_ENCONTRADO)])
        if sugestoes:
            return _resposta(estado, "confirmar_condominio", socorro + [_texto(_pergunta_confirmacao(sugestoes[0]))])
        estado["nome"] = AGUARDANDO_CONDOMINIO
        return _resposta(estado, "condominio_nao_encontrado", socorro + [_texto(CONDOMINIO_NAO_ENCONTRADO)])

    if nome == AGUARDANDO_DESCRICAO:
        estado["descricao"] = texto
        return _seguir_apos_descricao(estado, mensagem, abrir_chamado, socorro)

    if nome == AGUARDANDO_CONFIRMACAO:
        escolha = normalizar(texto)
        if estado.get("esperando_detalhe"):
            estado["descricao"] = f"{estado.get('descricao', '')} {texto}".strip()
            estado.pop("esperando_detalhe", None)
        elif escolha in EXPLICAR:
            estado["esperando_detalhe"] = True
            return _resposta(estado, "pedir_detalhe", socorro + [_texto("Pode detalhar o que está acontecendo?")])
        elif escolha not in ABRIR:
            return _resposta(estado, "oferecer_opcoes", socorro + _oferecer_opcoes())
        sucesso, respostas = _registrar(estado, mensagem, abrir_chamado, "Chamado registrado!")
        return _resposta(estado, "chamado_aberto" if sucesso else "falha_abrir", socorro + respostas)

    estado.setdefault("nome", INICIO)
    return _resposta(estado, "repetir", [])
