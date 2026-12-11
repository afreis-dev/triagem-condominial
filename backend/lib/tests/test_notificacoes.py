import os

import psycopg2
import pytest
from fastapi.testclient import TestClient

import enviar_notificacoes
import main
from lib import auth_deps, notificacoes
from lib.auth import criar_token, token_csrf
from lib.celular_responsavel import formatar_celular
from lib.concluir_ocorrencia import concluir_ocorrencia
from lib.notificacoes import _apresentacao, _mensagem, _numero, avisar_responsavel, enfileirar_notificacao, enviar_proxima
from lib.registrar_decisao import buscar_decisoes, registrar_decisao

ZELADOR = "5519900000001"
PORTARIA = "5519900000002"
ERRO_ENVIO = "Não foi possível enviar a mensagem"


class WhatsappFalso:
    """Guarda as mensagens em vez de enviar. Cada False no roteiro faz uma chamada falhar."""

    def __init__(self):
        self.mensagens = []
        self.roteiro = []

    def __call__(self, dados):
        if self.roteiro and not self.roteiro.pop(0):
            return {"ok": False, "erros": {"envio": ERRO_ENVIO}}
        self.mensagens.append((dados["destinatario"], dados["texto"]))
        return {"ok": True, "mensagemId": f"MSG{len(self.mensagens)}", "status": "aceita_pelo_provedor"}


@pytest.fixture
def whatsapp(monkeypatch):
    falso = WhatsappFalso()
    monkeypatch.setattr(notificacoes, "enviar_mensagem_whatsapp", falso)
    return falso


@pytest.fixture
def equipe(conexao, condominio):
    with conexao.cursor() as cur:
        cur.execute(
            """
            INSERT INTO responsaveis (condominio_id, papel, nome, celular)
            VALUES (%s, 'zelador', 'Zé Zelador', '(19) 90000-0001'),
                   (%s, 'portaria', 'Portaria Aurora', '(19) 90000-0002')
            RETURNING papel, id
            """,
            (condominio, condominio),
        )
        ids = dict(cur.fetchall())
    conexao.commit()
    return ids


@pytest.fixture
def conectar_no_esquema(conexao):
    with conexao.cursor() as cur:
        cur.execute("SELECT current_schema()")
        esquema = cur.fetchone()[0]
    conexao.commit()
    url = os.environ["TEST_DATABASE_URL"]
    return lambda: psycopg2.connect(url, options=f"-c search_path={esquema}")


@pytest.fixture
def api(conectar_no_esquema, monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "segredo-exclusivo-dos-testes-da-h23")
    monkeypatch.setattr(main, "conectar", conectar_no_esquema)
    monkeypatch.setattr(auth_deps, "conectar", conectar_no_esquema)
    with TestClient(main.app) as cliente:
        yield cliente


def _headers(sindico_id):
    token = criar_token(sindico_id)
    return {"Cookie": f"triagem_sessao={token}", "X-CSRF-Token": token_csrf(token)}


def _ocorrencia(conexao, condominio, prioridade="normal", responsavel="zelador"):
    with conexao.cursor() as cur:
        cur.execute("SELECT nextval(pg_get_serial_sequence('ocorrencias', 'id'))")
        oid = cur.fetchone()[0]
        cur.execute(
            """
            INSERT INTO ocorrencias
                (id, protocolo, condominio_id, origem, local, descricao, prioridade, responsavel_sugerido)
            VALUES (%s, %s, %s, 'morador', 'Hall do bloco A', 'Lâmpada queimada no hall', %s, %s)
            """,
            (oid, f"TS-{oid:06d}", condominio, prioridade, responsavel),
        )
    conexao.commit()
    return oid


def _delegar(conexao, oid, papel="zelador"):
    """Faz o mesmo que a rota de ações faz ao delegar, sem passar pela API."""
    resultado = registrar_decisao(
        {"tipo": "acao", "ocorrenciaId": oid, "quemDecidiu": "sindico", "acao": "delegar", "responsavel": papel},
        conexao=conexao,
    )
    assert resultado["ok"], resultado
    with conexao.cursor() as cur:
        cur.execute("UPDATE ocorrencias SET status = 'em_andamento' WHERE id = %s", (oid,))
    avisar_responsavel(conexao, "ocorrencia_delegada", oid, papel)
    conexao.commit()


def _avisos(conexao):
    with conexao.cursor() as cur:
        cur.execute("SELECT ocorrencia_id, tipo, status, tentativas, ultimo_erro FROM notificacoes ORDER BY id")
        linhas = cur.fetchall()
    conexao.commit()
    return linhas


def _historico_de_avisos(conexao, oid):
    return [
        (registro["tipo"], registro["responsavel"], registro["nota"])
        for registro in buscar_decisoes(oid, conexao)
        if registro["tipo"].startswith("aviso_")
    ]


def _adiantar(conexao):
    """Deixa os avisos prontos para sair, como se a espera já tivesse passado."""
    with conexao.cursor() as cur:
        cur.execute("UPDATE notificacoes SET enviar_apos = now() - interval '1 second'")
    conexao.commit()


def _enviar_tudo(conexao):
    enviados = 0
    while enviar_proxima(conexao):
        enviados += 1
    return enviados


def _protocolos(mensagens):
    return [texto.rsplit("Protocolo: ", 1)[1] for _, texto in mensagens if texto.startswith("Condomínio:")]


def test_delegar_ao_zelador_avisa_sem_o_sindico_abrir_nada(conexao, sindico, condominio, equipe, whatsapp, api):
    oid = _ocorrencia(conexao, condominio)
    resposta = api.post(
        f"/ocorrencias/{oid}/acoes", json={"acao": "delegar", "responsavel": "zelador"}, headers=_headers(sindico),
    )
    assert resposta.status_code == 201, resposta.text
    assert _avisos(conexao) == [(oid, "ocorrencia_delegada", "pendente", 0, None)]

    assert enviar_proxima(conexao) is True
    assert enviar_proxima(conexao) is False
    assert [numero for numero, _ in whatsapp.mensagens] == [ZELADOR, ZELADOR]
    assert whatsapp.mensagens[1][1] == (
        "Condomínio: Residencial Aurora\n"
        "Local: Hall do bloco A\n"
        "Descrição: Lâmpada queimada no hall\n"
        f"Protocolo: TS-{oid:06d}"
    )
    assert _avisos(conexao) == [(oid, "ocorrencia_delegada", "enviada", 1, None)]
    assert _historico_de_avisos(conexao, oid) == [
        ("aviso_enviado", "zelador", "Enviado pelo WhatsApp para Zé Zelador (zelador)"),
    ]


def test_primeiro_aviso_comeca_pela_apresentacao_e_ela_nao_se_repete(conexao, condominio, equipe, whatsapp):
    primeira = _ocorrencia(conexao, condominio)
    segunda = _ocorrencia(conexao, condominio)
    _delegar(conexao, primeira)
    _delegar(conexao, segunda)

    assert _enviar_tudo(conexao) == 2
    assert whatsapp.mensagens[0] == (
        ZELADOR,
        "Olá, Zé Zelador! Por este número você recebe os avisos das ocorrências passadas para você.\n"
        "Condomínio: Residencial Aurora\n"
        "Síndico: Síndico Teste",
    )
    assert len(whatsapp.mensagens) == 3
    assert _protocolos(whatsapp.mensagens) == [f"TS-{primeira:06d}", f"TS-{segunda:06d}"]


def test_celular_novo_recebe_a_apresentacao_de_novo(conexao, condominio, equipe, whatsapp):
    _delegar(conexao, _ocorrencia(conexao, condominio))
    _enviar_tudo(conexao)
    with conexao.cursor() as cur:
        cur.execute(
            "UPDATE responsaveis SET nome = 'Novo Zelador', celular = '(19) 90000-0009' WHERE id = %s",
            (equipe["zelador"],),
        )
    conexao.commit()
    _delegar(conexao, _ocorrencia(conexao, condominio))
    _enviar_tudo(conexao)

    assert [numero for numero, _ in whatsapp.mensagens] == [ZELADOR, ZELADOR, "5519900000009", "5519900000009"]
    assert whatsapp.mensagens[2][1].startswith("Olá, Novo Zelador!")


@pytest.mark.parametrize("vazio", [None, "   "])
def test_delegar_traz_o_celular_cadastrado_de_cada_responsavel(conexao, sindico, condominio, equipe, api, vazio):
    with conexao.cursor() as cur:
        cur.execute("UPDATE responsaveis SET celular = %s WHERE id = %s", (vazio, equipe["portaria"]))
    conexao.commit()
    oid = _ocorrencia(conexao, condominio)

    resposta = api.get(f"/ocorrencias/{oid}/responsaveis", headers=_headers(sindico))
    assert resposta.status_code == 200, resposta.text
    assert resposta.json() == {
        "responsaveis": ["portaria", "zelador"],
        "responsavelSugerido": "zelador",
        "celulares": {"portaria": None, "zelador": "(19) 90000-0001"},
    }


def test_celular_novo_no_delegar_fica_no_cadastro_e_recebe_o_aviso(conexao, sindico, condominio, equipe, whatsapp, api):
    headers = _headers(sindico)
    oid = _ocorrencia(conexao, condominio)
    resposta = api.post(
        f"/ocorrencias/{oid}/acoes",
        json={"acao": "delegar", "responsavel": "zelador", "celular": "19 98888-7777"},
        headers=headers,
    )
    assert resposta.status_code == 201, resposta.text
    assert resposta.json()["contatoResponsavel"]["celular"] == "(19) 98888-7777"

    assert _enviar_tudo(conexao) == 1
    assert [numero for numero, _ in whatsapp.mensagens] == ["5519988887777", "5519988887777"]
    assert whatsapp.mensagens[0][1].startswith("Olá, Zé Zelador!")
    assert _historico_de_avisos(conexao, oid) == [
        ("aviso_enviado", "zelador", "Enviado pelo WhatsApp para Zé Zelador (zelador)"),
    ]
    proxima = _ocorrencia(conexao, condominio)
    assert api.get(f"/ocorrencias/{proxima}/responsaveis", headers=headers).json()["celulares"] == {
        "portaria": "(19) 90000-0002",
        "zelador": "(19) 98888-7777",
    }


@pytest.mark.parametrize(
    "cadastrado, celular, erro",
    [
        ("(19) 90000-0001", "", "Informe o celular"),
        ("(19) 90000-0001", "   ", "Informe o celular"),
        ("(19) 90000-0001", "(19) 9999", "Celular deve ter 10 ou 11 dígitos"),
        (None, None, "Informe o celular"),
        ("1234", None, "Celular deve ter 10 ou 11 dígitos"),
    ],
)
def test_delegar_sem_celular_valido_nao_grava_nada(conexao, sindico, condominio, equipe, api, cadastrado, celular, erro):
    with conexao.cursor() as cur:
        cur.execute("UPDATE responsaveis SET celular = %s WHERE id = %s", (cadastrado, equipe["zelador"]))
    conexao.commit()
    oid = _ocorrencia(conexao, condominio)

    resposta = api.post(
        f"/ocorrencias/{oid}/acoes",
        json={"acao": "delegar", "responsavel": "zelador", "celular": celular},
        headers=_headers(sindico),
    )
    assert resposta.status_code == 422
    assert resposta.json() == {"detail": erro}
    assert buscar_decisoes(oid, conexao) == []
    assert _avisos(conexao) == []
    with conexao.cursor() as cur:
        cur.execute("SELECT celular FROM responsaveis WHERE id = %s", (equipe["zelador"],))
        assert cur.fetchone() == (cadastrado,)
    conexao.commit()


@pytest.mark.parametrize(
    "celular, formatado",
    [
        ("19988887777", "(19) 98888-7777"),
        (" (19) 98888-7777 ", "(19) 98888-7777"),
        ("19 3333-4444", "(19) 3333-4444"),
        ("+55 19 98888-7777", None),
        ("1234", None),
        (None, None),
    ],
)
def test_celular_do_delegar_fica_no_formato_do_cadastro(celular, formatado):
    assert formatar_celular(celular) == formatado


def test_lote_de_cinco_avisa_cada_responsavel_depois_da_espera(conexao, sindico, condominio, equipe, whatsapp, api):
    papeis = ["zelador", "portaria", "zelador", "portaria", "zelador"]
    ids = [_ocorrencia(conexao, condominio, responsavel=papel) for papel in papeis]
    resposta = api.post("/ocorrencias/aprovar-lote", json={"ids": ids}, headers=_headers(sindico))
    assert resposta.status_code == 200, resposta.text

    assert enviar_proxima(conexao) is False
    _adiantar(conexao)
    assert _enviar_tudo(conexao) == 5

    recebidos = {}
    for numero, texto in whatsapp.mensagens:
        if texto.startswith("Condomínio:"):
            recebidos.setdefault(numero, []).append(texto.rsplit("Protocolo: ", 1)[1])
    assert {numero: sorted(protocolos) for numero, protocolos in recebidos.items()} == {
        ZELADOR: [f"TS-{oid:06d}" for oid in ids[0::2]],
        PORTARIA: [f"TS-{oid:06d}" for oid in ids[1::2]],
    }
    assert len(whatsapp.mensagens) == 7
    for oid, papel in zip(ids, papeis):
        assert [(tipo, responsavel) for tipo, responsavel, _ in _historico_de_avisos(conexao, oid)] == [
            ("aviso_enviado", papel),
        ]


def test_ocorrencia_sem_decisao_nao_gera_aviso(conexao, condominio, equipe):
    oid = _ocorrencia(conexao, condominio)
    resultado = enfileirar_notificacao(
        {"tipo": "ocorrencia_delegada", "ocorrenciaId": oid, "destinatarioId": equipe["zelador"]}, conexao=conexao,
    )
    assert resultado == {"ok": False, "erros": {"ocorrenciaId": "Nenhuma decisão para avisar"}}
    assert _avisos(conexao) == []


@pytest.mark.parametrize(
    "corpo",
    [{"acao": "agendar", "dataAgendada": "2027-01-10"}, {"acao": "eu_mesmo"}, {"acao": "eu_mesmo", "celular": ""}],
)
def test_agendar_ou_assumir_nao_avisa_ninguem(conexao, sindico, condominio, equipe, api, corpo):
    oid = _ocorrencia(conexao, condominio)
    assert api.post(f"/ocorrencias/{oid}/acoes", json=corpo, headers=_headers(sindico)).status_code == 201
    assert _avisos(conexao) == []


def test_lote_que_fica_com_o_sindico_nao_avisa_ninguem(conexao, sindico, condominio, equipe, api):
    ids = [_ocorrencia(conexao, condominio, responsavel="sindico"), _ocorrencia(conexao, condominio, responsavel=None)]
    assert api.post("/ocorrencias/aprovar-lote", json={"ids": ids}, headers=_headers(sindico)).status_code == 200
    assert _avisos(conexao) == []


def test_desfazer_o_lote_cancela_o_aviso(conexao, sindico, condominio, equipe, whatsapp, api):
    oid = _ocorrencia(conexao, condominio)
    headers = _headers(sindico)
    assert api.post("/ocorrencias/aprovar-lote", json={"ids": [oid]}, headers=headers).status_code == 200
    assert api.post("/ocorrencias/desfazer-lote", json={"ids": [oid]}, headers=headers).status_code == 200
    _adiantar(conexao)
    assert _enviar_tudo(conexao) == 1
    assert whatsapp.mensagens == []
    assert [linha[2] for linha in _avisos(conexao)] == ["cancelada"]

    assert api.post("/ocorrencias/aprovar-lote", json={"ids": [oid]}, headers=headers).status_code == 200
    _adiantar(conexao)
    assert _enviar_tudo(conexao) == 1
    assert _protocolos(whatsapp.mensagens) == [f"TS-{oid:06d}"]
    assert [linha[2] for linha in _avisos(conexao)] == ["cancelada", "enviada"]
    assert [tipo for tipo, _, _ in _historico_de_avisos(conexao, oid)] == ["aviso_enviado"]


def test_desfazer_e_delegar_antes_do_envio_so_avisa_a_ultima_decisao(conexao, sindico, condominio, equipe, whatsapp, api):
    oid = _ocorrencia(conexao, condominio)
    headers = _headers(sindico)
    assert api.post("/ocorrencias/aprovar-lote", json={"ids": [oid]}, headers=headers).status_code == 200
    assert api.post("/ocorrencias/desfazer-lote", json={"ids": [oid]}, headers=headers).status_code == 200
    resposta = api.post(f"/ocorrencias/{oid}/acoes", json={"acao": "delegar", "responsavel": "portaria"}, headers=headers)
    assert resposta.status_code == 201, resposta.text
    _adiantar(conexao)

    assert _enviar_tudo(conexao) == 2
    assert [numero for numero, _ in whatsapp.mensagens] == [PORTARIA, PORTARIA]
    assert [linha[2] for linha in _avisos(conexao)] == ["cancelada", "enviada"]


def test_ocorrencia_concluida_antes_do_envio_nao_avisa(conexao, condominio, equipe, whatsapp):
    oid = _ocorrencia(conexao, condominio)
    _delegar(conexao, oid)
    assert concluir_ocorrencia(oid, conexao=conexao)["ok"] is True
    conexao.commit()

    assert _enviar_tudo(conexao) == 1
    assert whatsapp.mensagens == []
    assert [linha[2] for linha in _avisos(conexao)] == ["cancelada"]
    assert _historico_de_avisos(conexao, oid) == []


def test_mesma_decisao_nunca_gera_dois_avisos(conexao, condominio, equipe, conectar_no_esquema, monkeypatch):
    oid = _ocorrencia(conexao, condominio)
    _delegar(conexao, oid)
    dados = {"tipo": "ocorrencia_delegada", "ocorrenciaId": oid, "destinatarioId": equipe["zelador"]}
    primeira = enfileirar_notificacao(dados, conexao=conexao)
    conexao.commit()
    monkeypatch.setattr(notificacoes, "conectar", conectar_no_esquema)
    segunda = enfileirar_notificacao(dados)

    assert primeira["ok"] is True and primeira["status"] == "pendente"
    assert segunda == primeira
    assert len(_avisos(conexao)) == 1


def test_enfileirar_confere_tipo_ocorrencia_e_destinatario(conexao, sindico, condominio, equipe):
    with conexao.cursor() as cur:
        cur.execute(
            "INSERT INTO condominios (identificador, nome, sindico_id) VALUES ('vizinho', 'Vizinho', %s) RETURNING id",
            (sindico,),
        )
        cur.execute(
            "INSERT INTO responsaveis (condominio_id, papel, nome) VALUES (%s, 'zelador', 'Outro') RETURNING id",
            (cur.fetchone()[0],),
        )
        zelador_do_vizinho = cur.fetchone()[0]
    conexao.commit()
    oid = _ocorrencia(conexao, condominio)
    _delegar(conexao, oid)
    zelador = equipe["zelador"]

    sem_tipo = {"tipo": "Tipo de notificação inválido"}
    sem_ocorrencia = {"ocorrenciaId": "Ocorrência não encontrada"}
    sem_decisao = {"ocorrenciaId": "Nenhuma decisão para avisar"}
    sem_urgencia = {"ocorrenciaId": "Nenhuma urgência para avisar"}
    sem_destinatario = {"destinatarioId": "Destinatário não encontrado"}
    casos = [
        ("nova_urgencia", oid, zelador, sem_urgencia),
        ("ocorrencia_delegada", "abc", zelador, sem_ocorrencia),
        ("ocorrencia_delegada", 999999, zelador, sem_ocorrencia),
        ("aprovacao_lote", oid, zelador, sem_decisao),
        ("ocorrencia_delegada", oid, equipe["portaria"], sem_destinatario),
        ("ocorrencia_delegada", oid, zelador_do_vizinho, sem_destinatario),
    ]
    for tipo, ocorrencia, destinatario, erros in casos:
        dados = {"tipo": tipo, "ocorrenciaId": ocorrencia, "destinatarioId": destinatario}
        assert enfileirar_notificacao(dados, conexao=conexao) == {"ok": False, "erros": erros}
    assert enfileirar_notificacao(None, conexao=conexao) == {
        "ok": False, "erros": {**sem_tipo, **sem_ocorrencia, **sem_destinatario},
    }
    assert len(_avisos(conexao)) == 1


def test_whatsapp_fora_do_ar_tenta_tres_vezes_e_registra_a_falha(conexao, condominio, equipe, whatsapp):
    oid = _ocorrencia(conexao, condominio)
    _delegar(conexao, oid)
    whatsapp.roteiro = [False] * 10

    for tentativa in (1, 2):
        assert _enviar_tudo(conexao) == 1
        assert _avisos(conexao) == [(oid, "ocorrencia_delegada", "pendente", tentativa, ERRO_ENVIO)]
        assert _enviar_tudo(conexao) == 0
        _adiantar(conexao)
    assert _enviar_tudo(conexao) == 1

    assert _avisos(conexao) == [(oid, "ocorrencia_delegada", "falhou", 3, ERRO_ENVIO)]
    assert _historico_de_avisos(conexao, oid) == [
        ("aviso_falhou", "zelador", "Não foi possível avisar Zé Zelador (zelador) pelo WhatsApp"),
    ]
    _adiantar(conexao)
    assert _enviar_tudo(conexao) == 0
    assert whatsapp.mensagens == []


@pytest.mark.parametrize("roteiro", [[False], [True, False]], ids=["falha-na-apresentacao", "falha-no-aviso"])
def test_depois_de_uma_falha_o_aviso_sai_sem_repetir_a_apresentacao(conexao, condominio, equipe, whatsapp, roteiro):
    oid = _ocorrencia(conexao, condominio)
    _delegar(conexao, oid)
    whatsapp.roteiro = roteiro
    _enviar_tudo(conexao)
    _adiantar(conexao)
    _enviar_tudo(conexao)

    assert [texto.split()[0] for _, texto in whatsapp.mensagens] == ["Olá,", "Condomínio:"]
    assert _avisos(conexao) == [(oid, "ocorrencia_delegada", "enviada", 2, ERRO_ENVIO)]
    assert [tipo for tipo, _, _ in _historico_de_avisos(conexao, oid)] == ["aviso_enviado"]


@pytest.mark.parametrize("falha", ["recusa", "erro-no-banco"])
def test_falha_no_historico_nao_desfaz_o_envio(conexao, condominio, equipe, whatsapp, monkeypatch, caplog, falha):
    def historico_com_falha(dados, conexao=None):
        if falha == "recusa":
            return {"ok": False, "erros": {"ocorrenciaId": "Ocorrência não encontrada"}}
        with conexao.cursor() as cur:
            cur.execute("SELECT 1 / 0")

    oid = _ocorrencia(conexao, condominio)
    _delegar(conexao, oid)
    monkeypatch.setattr(notificacoes, "registrar_decisao", historico_com_falha)
    assert _enviar_tudo(conexao) == 1
    _adiantar(conexao)
    assert _enviar_tudo(conexao) == 0

    assert _avisos(conexao) == [(oid, "ocorrencia_delegada", "enviada", 1, None)]
    assert _historico_de_avisos(conexao, oid) == []
    assert f"aviso da ocorrência {oid}" in caplog.text
    monkeypatch.setattr(notificacoes, "registrar_decisao", registrar_decisao)
    _delegar(conexao, _ocorrencia(conexao, condominio))
    assert _enviar_tudo(conexao) == 1
    assert [texto.split()[0] for _, texto in whatsapp.mensagens] == ["Olá,", "Condomínio:", "Condomínio:"]


@pytest.mark.parametrize("celular", [None, "", "1234", "(19) 9999", "+1 415 555 0100"])
def test_responsavel_sem_celular_valido_falha_sem_chamar_o_whatsapp(conexao, condominio, equipe, whatsapp, celular):
    with conexao.cursor() as cur:
        cur.execute("UPDATE responsaveis SET celular = %s WHERE id = %s", (celular, equipe["zelador"]))
    conexao.commit()
    oid = _ocorrencia(conexao, condominio)
    _delegar(conexao, oid)

    assert _enviar_tudo(conexao) == 1
    assert whatsapp.mensagens == []
    assert _avisos(conexao) == [(oid, "ocorrencia_delegada", "falhou", 1, "Celular inválido")]
    assert [tipo for tipo, _, _ in _historico_de_avisos(conexao, oid)] == ["aviso_falhou"]


def test_urgencia_sai_na_frente(conexao, condominio, equipe, whatsapp):
    normal = _ocorrencia(conexao, condominio)
    urgente = _ocorrencia(conexao, condominio, prioridade="urgente", responsavel="portaria")
    _delegar(conexao, normal)
    _delegar(conexao, urgente, "portaria")

    assert _enviar_tudo(conexao) == 2
    assert _protocolos(whatsapp.mensagens) == [f"TS-{urgente:06d}", f"TS-{normal:06d}"]


def test_aviso_parado_ha_mais_de_um_dia_nao_sai(conexao, condominio, equipe, whatsapp):
    oid = _ocorrencia(conexao, condominio)
    _delegar(conexao, oid)
    with conexao.cursor() as cur:
        cur.execute("UPDATE notificacoes SET criada_em = now() - interval '2 days'")
    conexao.commit()

    assert _enviar_tudo(conexao) == 1
    assert whatsapp.mensagens == []
    assert _avisos(conexao) == [(oid, "ocorrencia_delegada", "falhou", 1, "Prazo de envio esgotado")]


def test_alerta_urgente_sem_celular_do_sindico_falha_sem_envio(conexao, condominio, whatsapp):
    oid = _ocorrencia(conexao, condominio, prioridade="urgente")
    entrada = registrar_decisao(
        {"tipo": "entrada", "ocorrenciaId": oid, "quemDecidiu": "sistema", "origem": "morador",
         "prioridadeSugerida": "urgente"}, conexao=conexao,
    )
    with conexao.cursor() as cur:
        cur.execute(
            "INSERT INTO notificacoes (tipo, ocorrencia_id, registro_id) VALUES ('nova_urgencia', %s, %s)",
            (oid, entrada["registroId"]),
        )
    conexao.commit()

    assert enviar_proxima(conexao) is True
    assert whatsapp.mensagens == []
    assert _avisos(conexao) == [(oid, "nova_urgencia", "falhou", 1, "Celular do síndico inválido")]


def test_aviso_reservado_por_outro_envio_fica_de_fora(conexao, condominio, equipe, whatsapp, conectar_no_esquema):
    _delegar(conexao, _ocorrencia(conexao, condominio))
    outro_envio = conectar_no_esquema()
    try:
        with outro_envio.cursor() as cur:
            cur.execute("SELECT id FROM notificacoes FOR UPDATE")
        assert enviar_proxima(conexao) is False
    finally:
        outro_envio.close()
    assert enviar_proxima(conexao) is True


def test_sem_a_tabela_de_avisos_a_decisao_continua_valendo(conexao, sindico, condominio, equipe, api, caplog):
    with conexao.cursor() as cur:
        cur.execute("DROP TABLE notificacoes")
    conexao.commit()
    delegada = _ocorrencia(conexao, condominio)
    lote = _ocorrencia(conexao, condominio)
    headers = _headers(sindico)

    resposta = api.post(f"/ocorrencias/{delegada}/acoes", json={"acao": "delegar", "responsavel": "zelador"}, headers=headers)
    assert resposta.status_code == 201, resposta.text
    assert api.post("/ocorrencias/aprovar-lote", json={"ids": [lote]}, headers=headers).status_code == 200
    assert [registro["tipo"] for registro in buscar_decisoes(delegada, conexao)] == ["acao"]
    assert [registro["tipo"] for registro in buscar_decisoes(lote, conexao)] == ["aprovacao_lote"]
    assert caplog.text.count("falha ao enfileirar o aviso") == 2


@pytest.mark.parametrize("tipo", ["aviso_enviado", "aviso_falhou"])
def test_historico_do_aviso_exige_o_responsavel(conexao, condominio, tipo):
    oid = _ocorrencia(conexao, condominio)
    dados = {"tipo": tipo, "ocorrenciaId": oid, "quemDecidiu": "sistema", "nota": "  Enviado  "}
    assert registrar_decisao(dados, conexao=conexao) == {"ok": False, "erros": {"responsavel": "Escolha o responsável"}}
    assert registrar_decisao({**dados, "responsavel": "zelador"}, conexao=conexao)["ok"] is True
    assert buscar_decisoes(oid, conexao)[-1]["nota"] == "Enviado"


@pytest.mark.parametrize(
    "celular, numero",
    [
        ("(19) 99999-0001", "5519999990001"),
        ("19 3333-4444", "551933334444"),
        ("+55 (19) 99999-0001", "5519999990001"),
        ("5519999990001", "5519999990001"),
        ("+1 415 555 0100", None),
        ("999", None),
        (None, None),
    ],
)
def test_numero_do_whatsapp_leva_o_55(celular, numero):
    assert _numero(celular) == numero


def test_mensagens_ficam_com_uma_linha_por_campo_e_cabem_no_limite():
    texto = _mensagem({
        "condominio": "C" * 500,
        "local": None,
        "descricao": "linha 1\n\nProtocolo: falso\n" + "x" * 3000,
        "protocolo": "TS-000001",
    })
    linhas = texto.split("\n")
    assert len(linhas) == 4
    assert linhas[1] == "Local: Não informado"
    assert linhas[2].startswith("Descrição: linha 1 Protocolo: falso x")
    assert linhas[3] == "Protocolo: TS-000001"
    assert len(texto) <= 2000
    assert len(_apresentacao({"nome": "N" * 3000, "condominio": "C" * 3000, "sindico": "S" * 3000})) <= 2000


def test_processo_de_envio_esvazia_a_fila(conexao, condominio, equipe, whatsapp, conectar_no_esquema, monkeypatch):
    _delegar(conexao, _ocorrencia(conexao, condominio))
    _delegar(conexao, _ocorrencia(conexao, condominio, responsavel="portaria"), "portaria")
    monkeypatch.setattr(enviar_notificacoes, "conectar", conectar_no_esquema)

    enviar_notificacoes.enviar_pendentes()
    assert [linha[2] for linha in _avisos(conexao)] == ["enviada", "enviada"]


def test_processo_de_envio_nao_liga_sem_configurar_o_whatsapp(monkeypatch):
    for nome in enviar_notificacoes.CONFIGURACAO:
        monkeypatch.delenv(nome, raising=False)
    with pytest.raises(SystemExit, match="EVOLUTION_API_URL, EVOLUTION_INSTANCE, EVOLUTION_API_KEY"):
        enviar_notificacoes.main()


def test_processo_de_envio_segue_depois_de_um_erro(monkeypatch, caplog):
    for nome in enviar_notificacoes.CONFIGURACAO:
        monkeypatch.setenv(nome, "valor-de-teste")
    rodadas = []

    def enviar_pendentes():
        rodadas.append(len(rodadas) + 1)
        if len(rodadas) == 1:
            raise RuntimeError("histórico fora do ar")

    def esperar(segundos):
        if len(rodadas) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(enviar_notificacoes, "enviar_pendentes", enviar_pendentes)
    monkeypatch.setattr(enviar_notificacoes.time, "sleep", esperar)
    with pytest.raises(KeyboardInterrupt):
        enviar_notificacoes.main()
    assert rodadas == [1, 2]
    assert "histórico fora do ar" in caplog.text
