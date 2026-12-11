try:
    from .classificar import aplicarTravaDeRisco, normalizar
    from .intencoes_chat import classificar_intencao, extrair_protocolo
except ImportError:
    from classificar import aplicarTravaDeRisco, normalizar
    from intencoes_chat import classificar_intencao, extrair_protocolo

from datetime import datetime
from zoneinfo import ZoneInfo

INICIO = "inicio"
AGUARDANDO_CONDOMINIO = "aguardando_condominio"
CONFIRMAR_CONDOMINIO = "confirmar_condominio"
AGUARDANDO_DESCRICAO = "aguardando_descricao"
AGUARDANDO_LOCAL = "aguardando_local"  # Conversas iniciadas antes da H34.
AGUARDANDO_CONFIRMACAO = "aguardando_confirmacao"
CONCLUIDO = "concluido"
AGUARDANDO_INTENCAO = "aguardando_intencao"
AGUARDANDO_RELATO = "aguardando_relato"
ESCOLHENDO_CHAMADO = "escolhendo_chamado"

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
ENVIAR_LEGADO = ("1", "enviar assim", "enviar", "sim")
EXPLICAR_LEGADO = ("2", "explicar melhor", "explicar")
SEM_CHAMADO = "Você não tem chamado em aberto. Para abrir um, é só me contar o que aconteceu."
CHAMADO_NAO_ENCONTRADO = "Não encontrei esse chamado em aberto para este número."
PERGUNTAR_INTENCAO = (
    "Você quer contar um problema novo ou consultar um chamado existente?\n"
    "1. Contar um problema novo\n"
    "2. Consultar um chamado existente"
)


def _data(valor):
    if not isinstance(valor, datetime):
        return "data não informada"
    return valor.astimezone(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y às %H:%M")


def _situacao(chamado):
    protocolo = chamado["protocolo"]
    if chamado["status"] == "nova":
        return f"Chamado {protocolo}: aguardando decisão do síndico desde {_data(chamado['criadaEm'])}."
    papel = chamado.get("responsavel") or "sindico"
    responsavel = {"sindico": "o síndico", "zelador": "o zelador", "portaria": "a portaria"}.get(papel, "o síndico")
    desde = chamado.get("decididaEm") or chamado["criadaEm"]
    return f"Chamado {protocolo}: em andamento, com {responsavel} desde {_data(desde)}."


def _acompanhar(estado, mensagem_id, whatsapp_id, consultar_chamados, protocolo=None):
    """Consulta sem transformar o comando em relato e sem perder o rascunho."""
    retorno = dict(estado)
    retorno.setdefault("nome", INICIO)
    retorno["ultima_mensagem_id"] = mensagem_id
    if retorno.get("nome") == CONCLUIDO:
        retorno = {"nome": INICIO, "condominio_id": retorno.get("condominio_id"),
                   "ultima_mensagem_id": mensagem_id}
    if consultar_chamados:
        chamados = consultar_chamados(whatsapp_id, protocolo) if protocolo else consultar_chamados(whatsapp_id)
    else:
        chamados = []
    if protocolo:
        resposta = _situacao(chamados[0]) if chamados else CHAMADO_NAO_ENCONTRADO
        return _resposta(retorno, "situacao_chamado" if chamados else "chamado_nao_encontrado", [_texto(resposta)])
    if not chamados:
        return _resposta(retorno, "sem_chamado", [_texto(SEM_CHAMADO)])
    if len(chamados) == 1:
        return _resposta(retorno, "situacao_chamado", [_texto(_situacao(chamados[0]))])
    lista = "\n".join(
        f"{i}. {chamado['protocolo']} — {'novo' if chamado['status'] == 'nova' else 'em andamento'}"
        for i, chamado in enumerate(chamados, 1)
    )
    escolha = {"nome": ESCOLHENDO_CHAMADO, "ultima_mensagem_id": mensagem_id,
               "retorno": retorno, "ids": [chamado["id"] for chamado in chamados]}
    return _resposta(escolha, "escolher_chamado", [_texto(
        f"Qual chamado você quer acompanhar? Responda com o número:\n{lista}"
    )])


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
    estado["versao_confirmacao"] = 2
    return _resposta(estado, "oferecer_opcoes", socorro + _oferecer_opcoes())


def processar_mensagem(mensagem, estado=None, abrir_chamado=None, buscar_condominio=None,
                       consultar_chamados=None):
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
    intencao = classificar_intencao(texto)

    if intencao == "acompanhar":
        base = estado.get("retorno", estado) if nome == ESCOLHENDO_CHAMADO else estado
        return _acompanhar(base, mensagem_id, mensagem.get("whatsappId"), consultar_chamados,
                           extrair_protocolo(texto))

    if nome == ESCOLHENDO_CHAMADO:
        ids = estado.get("ids", [])
        if texto.isascii() and texto.isdecimal() and 1 <= int(texto) <= len(ids):
            escolhido = ids[int(texto) - 1]
            chamados = consultar_chamados(mensagem.get("whatsappId")) if consultar_chamados else []
            retorno = dict(estado.get("retorno") or {"nome": INICIO})
            retorno.setdefault("nome", INICIO)
            retorno["ultima_mensagem_id"] = mensagem_id
            chamado = next((item for item in chamados if item["id"] == escolhido), None)
            resposta = _situacao(chamado) if chamado else "Esse chamado não está mais disponível para acompanhamento."
            return _resposta(retorno, "situacao_chamado", [_texto(resposta)])
        if intencao == "abrir":
            estado = dict(estado.get("retorno") or {"nome": INICIO})
            estado["nome"] = INICIO
            nome = INICIO
        else:
            return _resposta(estado, "escolher_chamado", [_texto(
                "Responda com o número de um chamado da lista, ou escreva acompanhar para atualizar."
            )])

    if nome == AGUARDANDO_INTENCAO:
        escolha = normalizar(texto)
        if escolha in ("2", "consultar", "ver chamado"):
            return _acompanhar(estado.get("retorno") or {"nome": INICIO}, mensagem_id,
                               mensagem.get("whatsappId"), consultar_chamados)
        if escolha in ("1", "abrir", "nova ocorrencia"):
            estado = dict(estado.get("retorno") or {"nome": INICIO})
            estado["nome"] = AGUARDANDO_RELATO
            estado["ultima_mensagem_id"] = mensagem_id
            return _resposta(estado, "pedir_relato", [_texto("Pode me contar o que aconteceu?")])
        if intencao == "ambiguo":
            return _resposta(estado, "esclarecer_intencao", [_texto(PERGUNTAR_INTENCAO)])
        estado = dict(estado.get("retorno") or {"nome": INICIO})
        nome = INICIO

    if nome == AGUARDANDO_RELATO:
        if intencao == "saudacao":
            return _resposta(estado, "pedir_relato", [_texto("Pode me contar o que aconteceu?")])
        estado["nome"] = INICIO
        nome = INICIO
        intencao = "abrir"

    if estado.get("condominio_id") and normalizar(texto) in TROCAR:
        estado["condominio_id"] = None
        estado.pop("sugestoes", None)
        estado["nome"] = AGUARDANDO_CONDOMINIO
        return _resposta(estado, "perguntar_condominio", socorro + [_texto(PERGUNTAR_CONDOMINIO)])

    if nome == CONCLUIDO:
        estado = {"nome": INICIO, "condominio_id": estado.get("condominio_id"), "ultima_mensagem_id": mensagem_id}
        if intencao != "abrir" or normalizar(texto).startswith(("obrigado", "obrigada", "valeu", "agradeco")):
            return _resposta(estado, "oferecer_novo", socorro + [_texto(OFERECER_NOVO)])
        nome = INICIO

    if nome == INICIO:
        if intencao == "ambiguo" and not estado.get("descricao"):
            pergunta = {"nome": AGUARDANDO_INTENCAO, "ultima_mensagem_id": mensagem_id,
                        "retorno": {"nome": INICIO, "condominio_id": estado.get("condominio_id")}}
            return _resposta(pergunta, "esclarecer_intencao", socorro + [_texto(PERGUNTAR_INTENCAO)])
        condominio_id = estado.get("condominio_id")
        estado = {"nome": INICIO, "condominio_id": condominio_id, "ultima_mensagem_id": mensagem_id}
        if condominio_id is None:
            if intencao == "abrir":
                estado["descricao"] = texto
            estado["nome"] = AGUARDANDO_CONDOMINIO
            return _resposta(estado, "perguntar_condominio", socorro + [_texto(PERGUNTAR_CONDOMINIO)])
        if intencao == "saudacao":
            return _perguntar_problema(estado, "perguntar_problema", socorro)
        estado["descricao"] = texto
        return _seguir_apos_descricao(estado, mensagem, abrir_chamado, socorro)

    if nome == AGUARDANDO_CONDOMINIO:
        achado = buscar_condominio(texto) if buscar_condominio is not None else {"id": None, "sugestoes": []}
        if achado.get("id"):
            estado["condominio_id"] = achado["id"]
            estado.pop("sugestoes", None)
            if estado.get("descricao"):
                return _seguir_apos_descricao(estado, mensagem, abrir_chamado, socorro)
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
            if estado.get("descricao"):
                return _seguir_apos_descricao(estado, mensagem, abrir_chamado, socorro)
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

    if nome == AGUARDANDO_LOCAL:
        estado["local"] = texto
        estado["nome"] = AGUARDANDO_CONFIRMACAO
        estado["versao_confirmacao"] = 1
        return _resposta(estado, "oferecer_envio", [_texto(
            "Quer enviar assim mesmo?\n1. Enviar assim\n2. Explicar melhor"
        )])

    if nome == AGUARDANDO_CONFIRMACAO:
        escolha = normalizar(texto)
        legado = estado.get("versao_confirmacao") != 2
        explicar = EXPLICAR_LEGADO if legado else EXPLICAR
        abrir = ENVIAR_LEGADO if legado else ABRIR
        if estado.get("esperando_detalhe"):
            estado["descricao"] = f"{estado.get('descricao', '')} {texto}".strip()
            estado.pop("esperando_detalhe", None)
        elif escolha in explicar:
            estado["esperando_detalhe"] = True
            return _resposta(estado, "pedir_detalhe", socorro + [_texto("Pode detalhar o que está acontecendo?")])
        elif escolha not in abrir:
            opcoes = ([_texto("Quer enviar assim mesmo?\n1. Enviar assim\n2. Explicar melhor")]
                      if legado else _oferecer_opcoes())
            return _resposta(estado, "oferecer_envio" if legado else "oferecer_opcoes", socorro + opcoes)
        sucesso, respostas = _registrar(estado, mensagem, abrir_chamado, "Chamado registrado!")
        return _resposta(estado, "chamado_aberto" if sucesso else "falha_abrir", socorro + respostas)

    estado.setdefault("nome", INICIO)
    return _resposta(estado, "repetir", [])
