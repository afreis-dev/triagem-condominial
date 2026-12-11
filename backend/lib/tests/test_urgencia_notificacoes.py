from lib import notificacoes
from lib.notificacoes import enfileirar_notificacao, enviar_proxima
from lib.salvar_ocorrencia import salvar_ocorrencia


def _formulario(condominio, descricao="Cheiro de gás na garagem"):
    return {
        "condominioId": condominio,
        "origem": "morador",
        "nome": "Morador Teste",
        "celular": "11900000000",
        "descricao": descricao,
    }


def _avisos(conexao):
    with conexao.cursor() as cur:
        cur.execute("SELECT tipo, ocorrencia_id, responsavel_id, status FROM notificacoes ORDER BY id")
        return cur.fetchall()


def test_classificacao_urgente_registra_um_alerta_para_o_sindico(conexao, condominio):
    resposta = salvar_ocorrencia(_formulario(condominio), conexao=conexao)
    oid = resposta["ocorrenciaId"]

    assert resposta["ok"] is True
    assert _avisos(conexao) == [("nova_urgencia", oid, None, "pendente")]
    primeiro = enfileirar_notificacao({"tipo": "nova_urgencia", "ocorrenciaId": oid}, conexao)
    segundo = enfileirar_notificacao({"tipo": "nova_urgencia", "ocorrenciaId": oid}, conexao)
    assert primeiro == segundo
    assert len(_avisos(conexao)) == 1


def test_classificacao_normal_nao_registra_alerta(conexao, condominio):
    resposta = salvar_ocorrencia(_formulario(condominio, "Lâmpada queimada no hall"), conexao=conexao)

    assert resposta["ok"] is True
    assert _avisos(conexao) == []


def test_alerta_vai_ao_sindico_do_condominio_com_link(conexao, sindico, condominio, monkeypatch):
    with conexao.cursor() as cur:
        cur.execute("UPDATE sindicos SET celular = %s WHERE id = %s", ("(11) 90000-0001", sindico))
    resposta = salvar_ocorrencia(_formulario(condominio), conexao=conexao)
    oid = resposta["ocorrenciaId"]
    conexao.commit()

    mensagens = []
    monkeypatch.setenv("APP_URL", "https://app.exemplo.com/")
    monkeypatch.setattr(notificacoes, "enviar_mensagem_whatsapp", lambda dados: mensagens.append(dados) or {"ok": True})

    assert enviar_proxima(conexao) is True
    assert enviar_proxima(conexao) is False
    assert mensagens == [{
        "destinatario": "5511900000001",
        "texto": (
            "Alerta de urgência\n"
            "Condomínio: Residencial Aurora\n"
            "Resumo: Cheiro de gás na garagem\n"
            f"Abrir no app: https://app.exemplo.com/ocorrencia/{oid}\n"
            "A decisão deve ser feita no app."
        ),
    }]
    assert _avisos(conexao) == [("nova_urgencia", oid, None, "enviada")]
    with conexao.cursor() as cur:
        cur.execute("SELECT responsavel, nota FROM registros_decisao WHERE ocorrencia_id = %s AND tipo = 'aviso_enviado'", (oid,))
        assert cur.fetchone() == ("sindico", "Alerta de urgência enviado ao síndico")


def test_alerta_usa_o_sindico_do_condominio_correto(conexao, sindico, condominio, monkeypatch):
    with conexao.cursor() as cur:
        cur.execute("UPDATE sindicos SET celular = %s WHERE id = %s", ("(11) 90000-0001", sindico))
        cur.execute("INSERT INTO sindicos (nome, celular) VALUES ('Outro síndico', '(11) 90000-0002') RETURNING id")
        outro_sindico = cur.fetchone()[0]
        cur.execute("INSERT INTO condominios (identificador, nome, sindico_id) VALUES ('outro', 'Outro condomínio', %s) RETURNING id", (outro_sindico,))
        outro_condominio = cur.fetchone()[0]
    salvar_ocorrencia(_formulario(outro_condominio), conexao=conexao)
    conexao.commit()

    numeros = []
    monkeypatch.setenv("APP_URL", "https://app.exemplo.com")
    monkeypatch.setattr(notificacoes, "enviar_mensagem_whatsapp", lambda dados: numeros.append(dados["destinatario"]) or {"ok": True})

    assert enviar_proxima(conexao) is True
    assert numeros == ["5511900000002"]


def test_falha_de_envio_pode_ser_tentada_de_novo(conexao, sindico, condominio, monkeypatch):
    with conexao.cursor() as cur:
        cur.execute("UPDATE sindicos SET celular = %s WHERE id = %s", ("(11) 90000-0001", sindico))
    oid = salvar_ocorrencia(_formulario(condominio), conexao=conexao)["ocorrenciaId"]
    conexao.commit()

    chamadas = []
    monkeypatch.setenv("APP_URL", "https://app.exemplo.com")
    monkeypatch.setattr(notificacoes, "enviar_mensagem_whatsapp", lambda dados: chamadas.append(dados) or {"ok": False, "erros": {"envio": "falhou"}})
    assert enviar_proxima(conexao) is True
    assert _avisos(conexao) == [("nova_urgencia", oid, None, "pendente")]
    assert enviar_proxima(conexao) is False
    assert len(chamadas) == 1


def test_url_local_permite_teste_em_desenvolvimento(conexao, sindico, condominio, monkeypatch):
    with conexao.cursor() as cur:
        cur.execute("UPDATE sindicos SET celular = %s WHERE id = %s", ("(11) 90000-0001", sindico))
    oid = salvar_ocorrencia(_formulario(condominio), conexao=conexao)["ocorrenciaId"]
    conexao.commit()

    chamadas = []
    monkeypatch.setenv("APP_URL", "http://localhost:8080")
    monkeypatch.setattr(notificacoes, "enviar_mensagem_whatsapp", lambda dados: chamadas.append(dados) or {"ok": True})

    assert enviar_proxima(conexao) is True
    assert len(chamadas) == 1
    assert f"http://localhost:8080/ocorrencia/{oid}" in chamadas[0]["texto"]
    assert _avisos(conexao) == [("nova_urgencia", oid, None, "enviada")]


def test_falha_ao_enfileirar_preserva_a_ocorrencia(conexao, condominio, monkeypatch):
    def falhar(*args, **kwargs):
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(notificacoes, "enfileirar_notificacao", falhar)
    resposta = salvar_ocorrencia(_formulario(condominio), conexao=conexao)

    assert resposta["ok"] is True
    with conexao.cursor() as cur:
        cur.execute("SELECT prioridade FROM ocorrencias WHERE id = %s", (resposta["ocorrenciaId"],))
        assert cur.fetchone() == ("urgente",)
    assert _avisos(conexao) == []
