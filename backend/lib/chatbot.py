try:
    from .classificar import aplicarTravaDeRisco, normalizar
except ImportError:
    from classificar import aplicarTravaDeRisco, normalizar

INICIO = "inicio"
AGUARDANDO_CONDOMINIO = "aguardando_condominio"
AGUARDANDO_LOCAL = "aguardando_local"
AGUARDANDO_CONFIRMACAO = "aguardando_confirmacao"
CONCLUIDO = "concluido"

LOCAIS = (
    "garagem", "hall", "elevador", "apartamento", "portaria",
    "salao", "piscina", "playground", "corredor", "bloco", "quadra",
)
OPCOES_LOCAL = ("garagem", "hall", "elevador", "meu apartamento", "outro")

TELEFONES_EMERGENCIA = (
    "Em emergência, ligue 192 (SAMU), 193 (Bombeiros) ou 190 (Polícia). "
    "O chatbot não substitui esse atendimento."
)
PERGUNTAR_CONDOMINIO = "Qual é o código do seu condomínio? Ele está no comunicado do síndico."
CONDOMINIO_NAO_ENCONTRADO = "Não encontrei esse condomínio. Confere o código e me envia de novo."
OFERECER_NOVO = "Seu chamado anterior já foi registrado. Se precisar abrir outro, me conte o que está acontecendo."
ENVIAR_ASSIM = ("1", "enviar assim", "enviar", "sim")
EXPLICAR = ("2", "explicar melhor", "explicar")


def _texto(valor):
    """Monta uma resposta de texto no formato que o envio espera."""
    return {"tipo": "texto", "texto": valor}


def _emergencia(texto):
    """Diz se o texto tem palavra de risco, pela mesma trava da classificação."""
    return bool(aplicarTravaDeRisco(texto, {"travada": False}).get("travada"))


def _tem_local(texto):
    """Diz se o texto já menciona algum local conhecido."""
    palavras = set(normalizar(texto).split())
    return any(local in palavras for local in LOCAIS)


def _perguntar_local():
    """Pergunta o local com opções numeradas."""
    opcoes = "\n".join(f"{i}. {opcao}" for i, opcao in enumerate(OPCOES_LOCAL, 1))
    return [_texto("Em qual local aconteceu o problema?\n" + opcoes)]


def _oferecer_envio():
    """Oferece enviar assim ou explicar melhor."""
    return [_texto("Quer enviar assim mesmo?\n1. Enviar assim\n2. Explicar melhor")]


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


def _resposta(estado, acao, respostas):
    """Formato de saída: estado atual, ação e mensagens a enviar."""
    return {"ok": True, "estado": estado["nome"], "acao": acao, "respostas": respostas, "conversa": estado}


def _seguir_apos_descricao(estado, mensagem, abrir_chamado):
    """Com condomínio e descrição em mãos, decide emergência, local ou confirmação."""
    texto = estado.get("descricao") or ""
    if _emergencia(texto):
        estado["nome"] = CONCLUIDO
        resultado = _abrir(estado, mensagem, abrir_chamado)
        return _resposta(estado, "abrir_emergencia", [
            _texto(TELEFONES_EMERGENCIA),
            _confirmacao(resultado, "Registrei o chamado."),
        ])
    if _tem_local(texto):
        estado["nome"] = AGUARDANDO_CONFIRMACAO
        return _resposta(estado, "oferecer_envio", _oferecer_envio())
    estado["nome"] = AGUARDANDO_LOCAL
    return _resposta(estado, "perguntar_local", _perguntar_local())


def processar_mensagem(mensagem, estado=None, abrir_chamado=None, resolver_condominio=None):
    """Decide a próxima ação da conversa e devolve as mensagens a enviar."""
    estado = dict(estado or {})
    mensagem_id = mensagem.get("mensagemId")
    texto = (mensagem.get("texto") or "").strip()

    if mensagem_id is not None and estado.get("ultima_mensagem_id") == mensagem_id:
        estado.setdefault("nome", INICIO)
        return _resposta(estado, "repetir", [])

    nome = estado.get("nome", INICIO)

    if nome == CONCLUIDO:
        estado = {
            "nome": INICIO,
            "condominio_id": estado.get("condominio_id"),
            "ultima_mensagem_id": mensagem_id,
        }
        return _resposta(estado, "oferecer_novo", [_texto(OFERECER_NOVO)])

    if nome == INICIO:
        condominio_id = estado.get("condominio_id")
        if condominio_id is None and resolver_condominio is not None:
            condominio_id = resolver_condominio(mensagem.get("instancia"))
        estado = {
            "nome": INICIO,
            "condominio_id": condominio_id,
            "ultima_mensagem_id": mensagem_id,
            "descricao": texto,
        }
        if condominio_id is None and resolver_condominio is not None:
            estado["nome"] = AGUARDANDO_CONDOMINIO
            return _resposta(estado, "perguntar_condominio", [_texto(PERGUNTAR_CONDOMINIO)])
        return _seguir_apos_descricao(estado, mensagem, abrir_chamado)

    estado["ultima_mensagem_id"] = mensagem_id

    if nome == AGUARDANDO_CONDOMINIO:
        condominio_id = resolver_condominio(texto) if resolver_condominio is not None else None
        if condominio_id is None:
            return _resposta(estado, "condominio_nao_encontrado", [_texto(CONDOMINIO_NAO_ENCONTRADO)])
        estado["condominio_id"] = condominio_id
        return _seguir_apos_descricao(estado, mensagem, abrir_chamado)

    if nome == AGUARDANDO_LOCAL:
        estado["local"] = texto
        estado["nome"] = AGUARDANDO_CONFIRMACAO
        return _resposta(estado, "oferecer_envio", _oferecer_envio())

    if nome == AGUARDANDO_CONFIRMACAO:
        escolha = normalizar(texto)
        if estado.get("esperando_detalhe"):
            estado["descricao"] = f"{estado.get('descricao', '')} {texto}".strip()
            estado.pop("esperando_detalhe", None)
        elif escolha in EXPLICAR:
            estado["esperando_detalhe"] = True
            return _resposta(estado, "pedir_detalhe", [_texto("Pode detalhar o que está acontecendo?")])
        elif escolha not in ENVIAR_ASSIM:
            return _resposta(estado, "oferecer_envio", _oferecer_envio())
        estado["nome"] = CONCLUIDO
        resultado = _abrir(estado, mensagem, abrir_chamado)
        return _resposta(estado, "chamado_aberto", [_confirmacao(resultado, "Chamado registrado!")])

    estado.setdefault("nome", INICIO)
    return _resposta(estado, "repetir", [])
