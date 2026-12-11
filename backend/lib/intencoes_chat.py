"""Identifica intenções evidentes sem usar IA nem palavras soltas como gatilho."""

import re

from .classificar import normalizar


SAUDACAO = re.compile(r"^(?:(?:oi|ola|opa|e ai|bom dia|boa tarde|boa noite)(?: tudo bem)?\b[ ]*)+")
CONSULTA = re.compile(
    r"\b(?:acompanhar|consultar|ver|saber|checar)\b.*\b(?:chamado|ocorrencia|protocolo|status|andamento|situacao)\b"
    r"|\b(?:qual|como)\b.*\b(?:status|andamento|situacao)\b.*\b(?:chamado|ocorrencia|protocolo)\b"
    r"|\b(?:meus? chamados?|minhas? ocorrencias?)\b"
    r"|\b(?:ja resolveram|ja resolveu|foi resolvido|quem ficou responsavel|como esta meu chamado|como ta meu chamado)\b"
)
ABERTURA = re.compile(
    r"\b(?:abrir|registrar|criar|fazer|reportar)\b.*\b(?:chamado|ocorrencia|reclamacao)\b"
    r"|\b(?:tem|esta|ta|estao|tenho|aconteceu|houve)\b"
    r"(?:(?!\b(?:chamado|ocorrencia|protocolo|status|andamento|situacao)\b).){0,80}"
    r"\b(?:vazamento|gas|fogo|fumaca|agua|luz|elevador|portao|barulho|infiltracao|problema|quebrado|parado|vazando)\b"
    r"|\b(?:quebrou|parou|queimou|vazando|vaza|apagou|entupiu|nao funciona|nao abre|nao fecha)\b"
    r"|\b(?:lampada.*queimada|barulho|cheiro de gas|sem luz|infiltracao|vazamento)\b"
    r"|\b(?:luz|lampada)\b.{0,50}\b(?:apagada|apagado)\b"
    r"|\b(?:agua|cano|tubulacao|torneira)\b.{0,50}\b(?:pingando|vazando|escorrendo)\b"
    r"|\b(?:portao|porta|elevador|interfone)\b.{0,60}\bnao (?:esta |ta )?(?:abrindo|fechando|funcionando)\b"
)
RELATO_ATUAL = re.compile(r"\b(?:tem|esta|ta|estao|tenho|aconteceu|houve|quebrou|parou|vazando|vaza|apagou|entupiu|nao funciona)\b")
CONSULTA_CURTA = {"acompanhar", "acompanhar chamado", "meus chamados", "minhas ocorrencias"}
PROTOCOLO = re.compile(r"\bts ?([0-9]{1,12})\b")


def extrair_protocolo(texto):
    """Extrai um protocolo inequívoco mesmo dentro de uma frase livre."""
    encontrados = {f"TS-{int(numero):06d}" for numero in PROTOCOLO.findall(normalizar(texto))}
    return next(iter(encontrados)) if len(encontrados) == 1 else None


def classificar_intencao(texto):
    """Devolve acompanhar, abrir, saudacao ou ambiguo para a primeira mensagem."""
    frase = normalizar(texto)
    frase = SAUDACAO.sub("", frase).strip()
    if not frase:
        return "saudacao"
    if frase in CONSULTA_CURTA or re.fullmatch(r"ts [0-9]{1,12}", frase):
        return "acompanhar"
    consulta = bool(CONSULTA.search(frase))
    abertura = bool(ABERTURA.search(frase))
    if "nao quero abrir" in frase and consulta:
        abertura = False
    if consulta and abertura and not RELATO_ATUAL.search(frase):
        abertura = False
    if consulta and not abertura:
        return "acompanhar"
    if abertura and not consulta:
        return "abrir"
    return "ambiguo"
