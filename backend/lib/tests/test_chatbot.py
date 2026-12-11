import pytest

from lib import chatbot
from lib.chatbot import processar_mensagem


@pytest.fixture(autouse=True)
def risco_sem_banco(monkeypatch):
    monkeypatch.setattr(
        chatbot, "_emergencia",
        lambda texto: any(p in texto.lower() for p in ("gás", "gas", "fogo", "incêndio", "fumaça")),
    )


def _msg(texto, mensagem_id="m1"):
    return {"mensagemId": mensagem_id, "instancia": "triagem", "whatsappId": "5511999999999", "texto": texto}


def _abrir_fake(registradas):
    def abrir(dados):
        registradas.append(dados)
        return {"ok": True, "protocolo": "TS-000123", "ocorrenciaId": 123}
    return abrir


def _abrir_falha(dados):
    return {"ok": False, "erros": {"celular": "Informe o celular"}}


def _buscar_fake(id=None, sugestoes=None):
    return lambda referencia: {"id": id, "sugestoes": sugestoes or []}


def _texto_das(resposta):
    return " ".join(r["texto"] for r in resposta["respostas"])


def test_primeiro_contato_pergunta_o_condominio():
    resposta = processar_mensagem(_msg("oi"), buscar_condominio=_buscar_fake())
    assert resposta["acao"] == "perguntar_condominio"
    assert resposta["estado"] == "aguardando_condominio"
    assert "condomínio" in _texto_das(resposta).lower()


def test_codigo_exato_resolve_e_pede_o_problema():
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake(id=9))
    segunda = processar_mensagem(_msg("VV-01", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(id=9))
    assert segunda["acao"] == "perguntar_problema"
    assert segunda["estado"] == "aguardando_descricao"
    assert segunda["conversa"]["condominio_id"] == 9


def test_nome_aproximado_pede_confirmacao_com_bairro():
    sug = [{"id": 9, "nome": "Residencial Aurora", "endereco": "Centro"}]
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake())
    segunda = processar_mensagem(_msg("residencial aurra", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(sugestoes=sug))
    assert segunda["acao"] == "confirmar_condominio"
    texto = _texto_das(segunda)
    assert "Residencial Aurora" in texto and "Centro" in texto


def test_confirma_sim_resolve_e_pede_o_problema():
    sug = [{"id": 9, "nome": "Residencial Aurora", "endereco": "Centro"}]
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake())
    segunda = processar_mensagem(_msg("aurora", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(sugestoes=sug))
    terceira = processar_mensagem(_msg("sim", "m3"), segunda["conversa"])
    assert terceira["acao"] == "perguntar_problema"
    assert terceira["conversa"]["condominio_id"] == 9


def test_confirma_nao_tenta_a_proxima_e_depois_pede_de_novo():
    sug = [
        {"id": 9, "nome": "Residencial Aurora", "endereco": None},
        {"id": 10, "nome": "Residencial Aura", "endereco": None},
    ]
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake())
    segunda = processar_mensagem(_msg("aur", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(sugestoes=sug))
    terceira = processar_mensagem(_msg("não", "m3"), segunda["conversa"])
    assert terceira["acao"] == "confirmar_condominio"
    assert "Residencial Aura" in _texto_das(terceira)
    quarta = processar_mensagem(_msg("não", "m4"), terceira["conversa"])
    assert quarta["acao"] == "condominio_nao_encontrado"
    assert quarta["estado"] == "aguardando_condominio"


def test_apos_a_descricao_oferece_explicar_ou_abrir():
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake(id=9))
    segunda = processar_mensagem(_msg("VV-01", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(id=9))
    terceira = processar_mensagem(_msg("a lâmpada queimou", "m3"), segunda["conversa"])
    assert terceira["acao"] == "oferecer_opcoes"
    texto = _texto_das(terceira)
    assert "Explicar ocorrência" in texto and "Abrir chamado" in texto


def test_abrir_chamado_abre_com_o_texto_e_protocolo():
    abertas = []
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake(id=9))
    segunda = processar_mensagem(_msg("VV-01", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(id=9))
    terceira = processar_mensagem(_msg("a lâmpada queimou", "m3"), segunda["conversa"])
    quarta = processar_mensagem(_msg("2", "m4"), terceira["conversa"], abrir_chamado=_abrir_fake(abertas))
    assert quarta["acao"] == "chamado_aberto"
    assert quarta["estado"] == "concluido"
    assert "TS-000123" in _texto_das(quarta)
    assert abertas[0]["descricao"] == "a lâmpada queimou"
    assert abertas[0]["condominioId"] == 9


def test_explicar_pede_detalhe_e_depois_abre():
    abertas = []
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake(id=9))
    segunda = processar_mensagem(_msg("VV-01", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(id=9))
    terceira = processar_mensagem(_msg("barulho estranho", "m3"), segunda["conversa"])
    quarta = processar_mensagem(_msg("1", "m4"), terceira["conversa"])
    assert quarta["acao"] == "pedir_detalhe"
    quinta = processar_mensagem(_msg("é vazamento no teto do hall", "m5"), quarta["conversa"], abrir_chamado=_abrir_fake(abertas))
    assert quinta["acao"] == "chamado_aberto"
    assert "vazamento no teto" in abertas[0]["descricao"]


def test_emergencia_manda_socorro_antes_de_perguntar_o_condominio():
    resposta = processar_mensagem(_msg("tem cheiro de gás"), buscar_condominio=_buscar_fake(id=9))
    assert resposta["acao"] == "perguntar_condominio"
    texto = _texto_das(resposta)
    assert "192" in texto and "193" in texto and "190" in texto


def test_morador_com_condominio_e_emergencia_abre_na_hora():
    abertas = []
    estado = {"nome": "inicio", "condominio_id": 9}
    resposta = processar_mensagem(_msg("tem cheiro de gás no hall"), estado, abrir_chamado=_abrir_fake(abertas))
    assert resposta["acao"] == "abrir_emergencia"
    assert len(abertas) == 1


def test_morador_que_ja_tem_condominio_nao_pergunta_de_novo():
    estado = {"nome": "inicio", "condominio_id": 9}
    resposta = processar_mensagem(_msg("a lâmpada queimou"), estado)
    assert resposta["acao"] == "oferecer_opcoes"
    assert resposta["conversa"]["condominio_id"] == 9


def test_trocar_condominio_pergunta_de_novo():
    estado = {"nome": "aguardando_descricao", "condominio_id": 9}
    resposta = processar_mensagem(_msg("trocar condomínio"), estado, buscar_condominio=_buscar_fake(id=9))
    assert resposta["acao"] == "perguntar_condominio"
    assert resposta["conversa"]["condominio_id"] is None


def test_depois_de_concluir_agradecimento_nao_abre_outro():
    abertas = []
    estado = {"nome": "concluido", "condominio_id": 9}
    resposta = processar_mensagem(_msg("obrigado! o gás já parou"), estado, abrir_chamado=_abrir_fake(abertas))
    assert resposta["acao"] == "oferecer_novo"
    assert resposta["estado"] == "inicio"
    assert abertas == []


def test_falha_ao_abrir_nao_diz_registrado_e_mantem_o_estado():
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake(id=9))
    segunda = processar_mensagem(_msg("VV-01", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(id=9))
    terceira = processar_mensagem(_msg("a lâmpada queimou", "m3"), segunda["conversa"])
    quarta = processar_mensagem(_msg("2", "m4"), terceira["conversa"], abrir_chamado=_abrir_falha)
    assert quarta["acao"] == "falha_abrir"
    assert quarta["estado"] != "concluido"
    assert "registrado" not in _texto_das(quarta).lower()


def test_falha_ao_abrir_na_emergencia_manda_socorro_e_avisa():
    estado = {"nome": "inicio", "condominio_id": 9}
    resposta = processar_mensagem(_msg("tem cheiro de gás no hall"), estado, abrir_chamado=_abrir_falha)
    assert resposta["acao"] == "falha_abrir"
    assert resposta["estado"] != "concluido"
    texto = _texto_das(resposta)
    assert "192" in texto
    assert "registrei" not in texto.lower()


def test_mensagem_duplicada_nao_avanca_a_conversa():
    abertas = []
    primeira = processar_mensagem(_msg("oi", "m1"), buscar_condominio=_buscar_fake(id=9))
    segunda = processar_mensagem(_msg("VV-01", "m2"), primeira["conversa"], buscar_condominio=_buscar_fake(id=9))
    terceira = processar_mensagem(_msg("a lâmpada queimou", "m3"), segunda["conversa"])
    repetida = processar_mensagem(_msg("a lâmpada queimou", "m3"), terceira["conversa"], abrir_chamado=_abrir_fake(abertas))
    assert repetida["acao"] == "repetir"
    assert abertas == []


def test_acompanhar_na_primeira_mensagem_nao_abre_ocorrencia():
    abertas = []
    resposta = processar_mensagem(
        _msg("oi, como está meu chamado?"), abrir_chamado=_abrir_fake(abertas),
        consultar_chamados=lambda _: [{"id": 7, "protocolo": "TS-000007", "status": "nova",
                                     "criadaEm": None}],
    )
    assert resposta["acao"] == "situacao_chamado"
    assert "TS-000007" in _texto_das(resposta)
    assert abertas == []


def test_escolha_de_chamado_confere_numero_novamente():
    from datetime import datetime, timezone

    base = [{"id": i, "protocolo": f"TS-{i:06d}", "status": "em_andamento",
             "criadaEm": datetime(2026, 12, i, tzinfo=timezone.utc),
             "decididaEm": datetime(2026, 12, i, tzinfo=timezone.utc),
             "responsavel": "sindico"} for i in (3, 2, 1)]
    chamadas = [base]
    consulta = lambda _: chamadas[0]
    primeira = processar_mensagem(_msg("acompanhar", "m1"), consultar_chamados=consulta)
    assert primeira["acao"] == "escolher_chamado"
    assert "1. TS-000003" in _texto_das(primeira)
    chamadas[0] = base[1:]
    segunda = processar_mensagem(_msg("1", "m2"), primeira["conversa"], consultar_chamados=consulta)
    assert "não está mais disponível" in _texto_das(segunda)


def test_protocolo_na_frase_responde_direto_sem_abrir_ocorrencia():
    chamados = [{"id": i, "protocolo": f"TS-{i:06d}", "status": "nova", "criadaEm": None}
                for i in (3, 2)]
    consultas = []
    abertas = []

    def consultar(remetente, protocolo=None):
        consultas.append((remetente, protocolo))
        return [item for item in chamados if protocolo is None or item["protocolo"] == protocolo]

    texto = "Eu gostaria de saber o status da ocorrência TS-000003"
    resposta = processar_mensagem(_msg(texto, "m1"), abrir_chamado=_abrir_fake(abertas),
                                 consultar_chamados=consultar)
    assert resposta["acao"] == "situacao_chamado"
    assert "Chamado TS-000003: aguardando decisão" in _texto_das(resposta)
    assert "TS-000002" not in _texto_das(resposta)
    assert consultas == [("5511999999999", "TS-000003")]
    assert abertas == []

    lista = processar_mensagem(_msg("acompanhar", "m2"), consultar_chamados=consultar)
    outra = processar_mensagem(_msg(texto.replace("000003", "000002"), "m3"), lista["conversa"],
                              consultar_chamados=consultar)
    assert outra["acao"] == "situacao_chamado"
    assert "TS-000002" in _texto_das(outra)
    assert outra["conversa"]["nome"] == "inicio"


def test_protocolo_de_outro_numero_nao_revela_chamado():
    resposta = processar_mensagem(
        _msg("Quero saber o status da ocorrência TS-000003"),
        consultar_chamados=lambda remetente, protocolo: [],
    )
    assert resposta["acao"] == "chamado_nao_encontrado"
    assert _texto_das(resposta) == "Não encontrei esse chamado em aberto para este número."


def test_consulta_interrompe_e_retoma_relato():
    primeira = processar_mensagem(_msg("tá vazando água", "m1"))
    consulta = processar_mensagem(_msg("acompanhar", "m2"), primeira["conversa"],
                                 consultar_chamados=lambda _: [])
    assert consulta["acao"] == "sem_chamado"
    assert consulta["conversa"]["nome"] == "aguardando_condominio"
    ultima = processar_mensagem(_msg("VV-01", "m3"), consulta["conversa"],
                               buscar_condominio=_buscar_fake(id=9))
    assert ultima["acao"] == "oferecer_opcoes"
    assert ultima["conversa"]["descricao"] == "tá vazando água"


def test_novo_problema_sai_da_escolha_de_chamado():
    chamados = [{"id": id_, "protocolo": f"TS-{id_:06d}", "status": "nova", "criadaEm": None}
                for id_ in (2, 1)]
    primeira = processar_mensagem(_msg("acompanhar", "m1"), consultar_chamados=lambda _: chamados)
    segunda = processar_mensagem(_msg("a lâmpada está queimada no hall", "m2"), primeira["conversa"])
    assert segunda["acao"] == "perguntar_condominio"
    assert segunda["conversa"]["descricao"] == "a lâmpada está queimada no hall"


def test_saudacao_nao_vira_descricao():
    resposta = processar_mensagem(_msg("oi"))
    assert resposta["acao"] == "perguntar_condominio"
    assert "descricao" not in resposta["conversa"]


def test_ambiguidade_so_pede_esclarecimento_uma_vez():
    primeira = processar_mensagem(_msg("preciso de ajuda", "m1"))
    assert primeira["acao"] == "esclarecer_intencao"
    assert primeira["respostas"][0]["texto"] == (
        "Você quer contar um problema novo ou consultar um chamado existente?\n"
        "1. Contar um problema novo\n"
        "2. Consultar um chamado existente"
    )
    segunda = processar_mensagem(_msg("1", "m2"), primeira["conversa"])
    assert segunda["acao"] == "pedir_relato"
    terceira = processar_mensagem(_msg("lâmpada queimada no hall", "m3"), segunda["conversa"])
    assert terceira["acao"] == "perguntar_condominio"
    quarta = processar_mensagem(_msg("VV-01", "m4"), terceira["conversa"],
                               buscar_condominio=_buscar_fake(id=9))
    assert quarta["acao"] == "oferecer_opcoes"


def test_relato_apos_escolha_de_abrir_nao_volta_a_perguntar_intencao():
    primeira = processar_mensagem(_msg("preciso de ajuda", "m1"))
    escolha = processar_mensagem(_msg("1", "m2"), primeira["conversa"])
    relato = processar_mensagem(_msg("O hall ficou escuro ontem", "m3"), escolha["conversa"])
    assert relato["acao"] == "perguntar_condominio"
    assert relato["conversa"]["descricao"] == "O hall ficou escuro ontem"


def test_confirmacao_antiga_mantem_significado_do_numero_um():
    abertas = []
    estado = {"nome": "aguardando_confirmacao", "condominio_id": 9,
              "descricao": "lâmpada queimada no hall"}
    resposta = processar_mensagem(_msg("1", "m2"), estado, abrir_chamado=_abrir_fake(abertas))
    assert resposta["acao"] == "chamado_aberto"
    assert abertas[0]["descricao"] == "lâmpada queimada no hall"


def test_confirmacao_nova_mantem_significado_do_numero_um():
    estado = {"nome": "aguardando_confirmacao", "condominio_id": 9,
              "descricao": "lâmpada queimada no hall", "versao_confirmacao": 2}
    resposta = processar_mensagem(_msg("1", "m2"), estado)
    assert resposta["acao"] == "pedir_detalhe"
    assert resposta["conversa"]["esperando_detalhe"] is True


def test_consulta_por_protocolo_durante_escolha_de_condominio_preserva_relato():
    estado = {"nome": "aguardando_condominio", "descricao": "portão quebrado"}
    consulta = processar_mensagem(
        _msg("Qual o status da ocorrência TS-000003?", "m2"), estado,
        consultar_chamados=lambda remetente, protocolo: [
            {"id": 3, "protocolo": protocolo, "status": "nova", "criadaEm": None}
        ],
    )
    assert consulta["acao"] == "situacao_chamado"
    assert consulta["conversa"]["descricao"] == "portão quebrado"
    resposta = processar_mensagem(_msg("VV-01", "m3"), consulta["conversa"],
                                 buscar_condominio=_buscar_fake(id=9))
    assert resposta["acao"] == "oferecer_opcoes"
    assert resposta["conversa"]["descricao"] == "portão quebrado"
