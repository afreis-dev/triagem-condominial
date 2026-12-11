import pytest

from lib.intencoes_chat import classificar_intencao, extrair_protocolo


@pytest.mark.parametrize(("texto", "esperada"), [
    ("oi", "saudacao"),
    ("Bom dia, tudo bem?", "saudacao"),
    ("Acompanhar", "acompanhar"),
    ("Oi, como está meu chamado?", "acompanhar"),
    ("Quero ver meus chamados", "acompanhar"),
    ("Qual o andamento da ocorrência?", "acompanhar"),
    ("Já resolveram o TS-000123?", "acompanhar"),
    ("Não quero abrir outro, quero acompanhar meu chamado", "acompanhar"),
    ("Eu gostaria de saber o status da ocorrência TS-000003", "acompanhar"),
    ("Quero saber como está o chamado do portão da garagem e quem ficou responsável por ele.", "acompanhar"),
    ("Como está a situação do chamado do elevador?", "acompanhar"),
    ("O síndico já resolveu o problema da garagem?", "acompanhar"),
    ("Tem cheiro de gás agora", "abrir"),
    ("O elevador está parado", "abrir"),
    ("Oi, o portão quebrou", "abrir"),
    ("Lâmpada queimada no hall", "abrir"),
    ("A luz do hall está apagada desde ontem.", "abrir"),
    ("A água está pingando no corredor.", "abrir"),
    ("O portão da garagem não está abrindo.", "abrir"),
    ("Barulho no apartamento", "abrir"),
    ("Quero registrar uma ocorrência", "abrir"),
    ("Preciso de ajuda", "ambiguo"),
    ("Quero falar sobre um chamado", "ambiguo"),
    ("Acompanhar a obra no hall", "ambiguo"),
    ("O elevador está parado e quero consultar meu chamado anterior", "ambiguo"),
    ("A água está pingando e quero consultar meu chamado anterior", "ambiguo"),
    ("O portão não está funcionando e quero consultar meu chamado anterior", "ambiguo"),
])
def test_identifica_intencao_sem_ia(texto, esperada):
    assert classificar_intencao(texto) == esperada


@pytest.mark.parametrize(("texto", "protocolo"), [
    ("Eu gostaria de saber o status da ocorrência TS-000003", "TS-000003"),
    ("Como está o ts 3?", "TS-000003"),
    ("TS-000003 ou TS-000002", None),
    ("Quero acompanhar meu chamado", None),
])
def test_extrai_protocolo_inequivoco(texto, protocolo):
    assert extrair_protocolo(texto) == protocolo
