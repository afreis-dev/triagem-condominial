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
AGUARDANDO_LOCAL = "aguardando_local"
AGUARDANDO_CONFIRMACAO = "aguardando_confirmacao"
CONCLUIDO = "concluido"
AGUARDANDO_INTENCAO = "aguardando_intencao"
AGUARDANDO_RELATO = "aguardando_relato"
ESCOLHENDO_CHAMADO = "escolhendo_chamado"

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
SEM_CHAMADO = "Você não tem chamado em aberto. Para abrir um, é só me contar o que aconteceu."
CHAMADO_NAO_ENCONTRADO = "Não encontrei esse chamado em aberto para este número."
AJUDA_INICIAL = "Oi! Pode me contar o que aconteceu. Para consultar um chamado, escreva acompanhar."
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
    chamados = consultar_chamados(whatsapp_id, protocolo) if consultar_chamados and protocolo else (
        consultar_chamados(whatsapp_id) if consultar_chamados else []
    )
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


def processar_mensagem(mensagem, estado=None, abrir_chamado=None, resolver_condominio=None,
                       consultar_chamados=None):
    """Decide a próxima ação da conversa e devolve as mensagens a enviar."""
    estado = dict(estado or {})
    mensagem_id = mensagem.get("mensagemId")
    texto = (mensagem.get("texto") or "").strip()

    if mensagem_id is not None and estado.get("ultima_mensagem_id") == mensagem_id:
        estado.setdefault("nome", INICIO)
        return _resposta(estado, "repetir", [])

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
            estado["ultima_mensagem_id"] = mensagem_id
            return _resposta(estado, "escolher_chamado", [_texto("Responda com o número de um chamado da lista, ou escreva acompanhar para atualizar.")])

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
            estado["ultima_mensagem_id"] = mensagem_id
            return _resposta(estado, "esclarecer_intencao", [_texto(PERGUNTAR_INTENCAO)])
        estado = dict(estado.get("retorno") or {"nome": INICIO})
        nome = INICIO

    if nome == AGUARDANDO_RELATO:
        if intencao == "saudacao":
            estado["ultima_mensagem_id"] = mensagem_id
            return _resposta(estado, "pedir_relato", [_texto("Pode me contar o que aconteceu?")])
        estado["nome"] = INICIO
        nome = INICIO

    if nome == CONCLUIDO:
        estado = {
            "nome": INICIO,
            "condominio_id": estado.get("condominio_id"),
            "ultima_mensagem_id": mensagem_id,
        }
        if intencao != "abrir" or normalizar(texto).startswith(("obrigado", "obrigada", "valeu", "agradeco")):
            return _resposta(estado, "oferecer_novo", [_texto(OFERECER_NOVO)])
        nome = INICIO

    if nome == INICIO:
        if intencao == "saudacao":
            estado["nome"] = INICIO
            estado["ultima_mensagem_id"] = mensagem_id
            return _resposta(estado, "saudacao", [_texto(AJUDA_INICIAL)])
        if intencao == "ambiguo":
            pergunta = {"nome": AGUARDANDO_INTENCAO, "ultima_mensagem_id": mensagem_id,
                        "retorno": {"nome": INICIO, "condominio_id": estado.get("condominio_id")}}
            return _resposta(pergunta, "esclarecer_intencao", [_texto(PERGUNTAR_INTENCAO)])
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
            respostas = [_texto(TELEFONES_EMERGENCIA)] if _emergencia(texto) else []
            return _resposta(estado, "perguntar_condominio", respostas + [_texto(PERGUNTAR_CONDOMINIO)])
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
