
"""Testes de persistência do backend no esquema real do Alembic."""

import importlib
import os
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import psycopg2
import pytest
from sqlalchemy.engine import make_url

from backend.lib.salvar_ocorrencia import salvar_ocorrencia
from backend.lib.registrar_decisao import registrar_decisao
from backend.lib.concluir_ocorrencia import concluir_ocorrencia
from backend.lib.whatsapp import receber_mensagem_whatsapp
from backend.lib import notificacoes
from backend.lib.notificacoes import enfileirar_notificacao


modulo_salvar = importlib.import_module(
    "backend.lib.salvar_ocorrencia"
)


@pytest.fixture(autouse=True)
def ia_desligada(monkeypatch):
    monkeypatch.delenv("IA_ATIVA", raising=False)


@pytest.fixture
def conexao():
    url = os.environ.get("TEST_DATABASE_URL")

    if not url:
        pytest.fail("Execute usando: task db-test")

    banco = make_url(url)

    assert banco.host in ("localhost", "127.0.0.1")
    assert re.fullmatch(
        r"triagem_test_[0-9a-f]{12}",
        banco.database or "",
    ), "Banco de teste inválido"

    conn = psycopg2.connect(url)

    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


@pytest.fixture
def condominio(conexao):
    with conexao.cursor() as cur:
        cur.execute(
            """
            INSERT INTO sindicos (nome)
            VALUES ('Síndico de teste')
            RETURNING id
            """
        )
        sindico_id = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO condominios
                (identificador, nome, sindico_id)
            VALUES (%s, %s, %s)
            RETURNING id
            """,
            (
                f"teste-{uuid.uuid4().hex[:8]}",
                "Condomínio de teste",
                sindico_id,
            ),
        )

        return cur.fetchone()[0]


def criar_ocorrencia(conexao, condominio):
    resultado = salvar_ocorrencia(
        {
            "condominioId": condominio,
            "origem": "morador",
            "nome": "Morador de teste",
            "apartamento": "101",
            "celular": "11999990000",
            "descricao": "Lâmpada do hall queimada",
        },
        conexao=conexao,
    )

    assert resultado["ok"] is True
    return resultado


def test_registro_e_protocolo(conexao, condominio):
    resultado = criar_ocorrencia(conexao, condominio)
    ocorrencia_id = resultado["ocorrenciaId"]

    assert resultado["protocolo"] == (
        f"TS-{ocorrencia_id:06d}"
    )

    with conexao.cursor() as cur:
        cur.execute(
            """
            SELECT condominio_id, protocolo, status,
                   prioridade, celular
            FROM ocorrencias
            WHERE id = %s
            """,
            (ocorrencia_id,),
        )

        vinculo, protocolo, status, prioridade, celular = (
            cur.fetchone()
        )

        assert vinculo == condominio
        assert protocolo == resultado["protocolo"]
        assert status == "nova"
        assert prioridade in (
            "urgente", "alta", "normal", "baixa"
        )
        assert celular == "11999990000"


def test_registro_whatsapp(conexao, condominio):
    resultado = salvar_ocorrencia(
        {
            "condominioId": condominio,
            "origem": "whatsapp_sindico",
            "descricao": "Portão da garagem travado",
        },
        conexao=conexao,
    )

    assert resultado["ok"] is True

    with conexao.cursor() as cur:
        cur.execute(
            """
            SELECT origem, nome, celular
            FROM ocorrencias
            WHERE id = %s
            """,
            (resultado["ocorrenciaId"],),
        )

        assert cur.fetchone() == (
            "whatsapp_sindico", None, None
        )


def test_mensagem_whatsapp_persistida_uma_vez(conexao):
    dados = {
        "mensagemId": "ABC123",
        "instancia": "triagem-sindico",
        "whatsappId": "5511999999999",
        "tipo": "texto",
        "texto": "Tem um vazamento no bloco A",
    }

    assert receber_mensagem_whatsapp(dados, conexao=conexao) == {
        "ok": True, "mensagemId": "ABC123", "nova": True,
    }
    assert receber_mensagem_whatsapp(dados, conexao=conexao) == {
        "ok": True, "mensagemId": "ABC123", "nova": False,
    }

    with conexao.cursor() as cur:
        cur.execute(
            "SELECT instancia, mensagem_id, whatsapp_id, tipo, texto, status "
            "FROM mensagens_whatsapp"
        )
        assert cur.fetchall() == [
            ("triagem-sindico", "ABC123", "5511999999999", "texto",
             "Tem um vazamento no bloco A", "pendente"),
        ]


def test_mensagem_whatsapp_mesmo_id_em_outra_instancia(conexao):
    dados = {
        "mensagemId": "ABC123", "instancia": "instancia-a",
        "whatsappId": "5511999999999", "tipo": "texto", "texto": "Teste",
    }
    assert receber_mensagem_whatsapp(dados, conexao=conexao)["nova"] is True
    assert receber_mensagem_whatsapp({**dados, "instancia": "instancia-b"}, conexao=conexao)["nova"] is True


def test_mensagem_whatsapp_concorrente_e_registrada_uma_vez(conexao):
    mensagem_id = f"teste-{uuid.uuid4().hex}"
    dados = {
        "mensagemId": mensagem_id, "instancia": "instancia-concorrente",
        "whatsappId": "5511999999999", "tipo": "texto", "texto": "Teste",
    }
    inicio = Barrier(2)

    def receber():
        inicio.wait(timeout=5)
        return receber_mensagem_whatsapp(dados)

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            tarefas = [executor.submit(receber) for _ in range(2)]
            resultados = [tarefa.result() for tarefa in tarefas]

        assert sorted(resultado["nova"] for resultado in resultados) == [False, True]
        with conexao.cursor() as cur:
            cur.execute(
                "SELECT count(*) FROM mensagens_whatsapp WHERE instancia = %s AND mensagem_id = %s",
                (dados["instancia"], mensagem_id),
            )
            assert cur.fetchone()[0] == 1
    finally:
        with psycopg2.connect(os.environ["TEST_DATABASE_URL"]) as limpeza:
            with limpeza.cursor() as cur:
                cur.execute(
                    "DELETE FROM mensagens_whatsapp WHERE instancia = %s AND mensagem_id = %s",
                    (dados["instancia"], mensagem_id),
                )


def test_mensagem_whatsapp_invalida_nao_e_gravada(conexao):
    resultado = receber_mensagem_whatsapp({"mensagemId": ""}, conexao=conexao)
    assert resultado["ok"] is False
    assert resultado["erros"]["mensagemId"] == "Identificador inválido"
    with conexao.cursor() as cur:
        cur.execute("SELECT count(*) FROM mensagens_whatsapp")
        assert cur.fetchone()[0] == 0


def test_falha_classificacao_preserva_ocorrencia(
    conexao, condominio, monkeypatch
):
    def classificacao_com_falha(texto):
        raise RuntimeError("Falha simulada")

    monkeypatch.setattr(
        modulo_salvar,
        "classificar",
        classificacao_com_falha,
    )

    resultado = criar_ocorrencia(conexao, condominio)
    ocorrencia_id = resultado["ocorrenciaId"]

    with conexao.cursor() as cur:
        cur.execute(
            """
            SELECT status, prioridade, motivo
            FROM ocorrencias
            WHERE id = %s
            """,
            (ocorrencia_id,),
        )

        assert cur.fetchone() == (
            "nova",
            None,
            "não classificada, revisar",
        )

        cur.execute(
            """
            SELECT tipo, prioridade_sugerida
            FROM registros_decisao
            WHERE ocorrencia_id = %s
            """,
            (ocorrencia_id,),
        )

        assert cur.fetchall() == [
            ("entrada", None)
        ]


def test_registro_de_decisao(conexao, condominio):
    resultado = criar_ocorrencia(conexao, condominio)
    ocorrencia_id = resultado["ocorrenciaId"]

    with conexao.cursor() as cur:
        cur.execute(
            """
            SELECT prioridade
            FROM ocorrencias
            WHERE id = %s
            """,
            (ocorrencia_id,),
        )
        prioridade = cur.fetchone()[0]

    resultado = registrar_decisao(
        {
            "ocorrenciaId": ocorrencia_id,
            "tipo": "prioridade_confirmada",
            "quemDecidiu": "sindico",
            "prioridadeSugerida": prioridade,
            "prioridadeFinal": prioridade,
        },
        conexao=conexao,
    )

    assert resultado["ok"] is True

    with conexao.cursor() as cur:
        cur.execute(
            """
            SELECT tipo, quem_decidiu, prioridade_final
            FROM registros_decisao
            WHERE id = %s
            """,
            (resultado["registroId"],),
        )

        assert cur.fetchone() == (
            "prioridade_confirmada",
            "sindico",
            prioridade,
        )


def test_conclusao_e_historico(conexao, condominio):
    resultado = criar_ocorrencia(conexao, condominio)
    ocorrencia_id = resultado["ocorrenciaId"]

    # Uma ocorrência nova não pode ser concluída.
    assert concluir_ocorrencia(
        ocorrencia_id,
        conexao=conexao,
    )["ok"] is False

    acao = registrar_decisao(
        {
            "ocorrenciaId": ocorrencia_id,
            "tipo": "acao",
            "quemDecidiu": "sindico",
            "acao": "eu_mesmo",
        },
        conexao=conexao,
    )

    assert acao["ok"] is True

    # Prepara o estado exigido pela H13.
    # A transição real da H11 pertence ao fluxo da aplicação.
    with conexao.cursor() as cur:
        cur.execute(
            """
            UPDATE ocorrencias
            SET status = 'em_andamento'
            WHERE id = %s
            """,
            (ocorrencia_id,),
        )

    resultado = concluir_ocorrencia(
        ocorrencia_id,
        conexao=conexao,
    )

    assert resultado["ok"] is True

    with conexao.cursor() as cur:
        cur.execute(
            """
            SELECT status, concluida_em
            FROM ocorrencias
            WHERE id = %s
            """,
            (ocorrencia_id,),
        )

        status, concluida_em = cur.fetchone()

        assert status == "concluida"
        assert concluida_em is not None

        cur.execute(
            """
            SELECT tipo
            FROM registros_decisao
            WHERE ocorrencia_id = %s
            ORDER BY id
            """,
            (ocorrencia_id,),
        )

        assert cur.fetchall() == [
            ("entrada",),
            ("acao",),
            ("conclusao",),
        ]


def test_fk_invalida_rejeitada(conexao):
    with conexao.cursor() as cur:
        with pytest.raises(
            psycopg2.errors.ForeignKeyViolation
        ):
            cur.execute(
                """
                INSERT INTO ocorrencias
                    (protocolo, condominio_id,
                     origem, descricao)
                VALUES (%s, -1, 'morador', 'Teste')
                """,
                (f"TEST-{uuid.uuid4().hex[:12]}",),
            )


def test_identificador_duplicado_rejeitado(
    conexao, condominio
):
    with conexao.cursor() as cur:
        cur.execute(
            """
            SELECT identificador
            FROM condominios
            WHERE id = %s
            """,
            (condominio,),
        )

        identificador = cur.fetchone()[0]

        with pytest.raises(
            psycopg2.errors.UniqueViolation
        ):
            cur.execute(
                """
                INSERT INTO condominios
                    (identificador, nome)
                VALUES (%s, 'Duplicado')
                """,
                (identificador,),
            )


def delegar_ao_zelador(conexao, condominio):
    with conexao.cursor() as cur:
        cur.execute(
            """
            INSERT INTO responsaveis (condominio_id, papel, nome, celular)
            VALUES (%s, 'zelador', 'Zelador de teste', '(11) 90000-0000')
            RETURNING id
            """,
            (condominio,),
        )
        responsavel_id = cur.fetchone()[0]

    ocorrencia_id = criar_ocorrencia(conexao, condominio)["ocorrenciaId"]
    decisao = registrar_decisao(
        {
            "ocorrenciaId": ocorrencia_id,
            "tipo": "acao",
            "quemDecidiu": "sindico",
            "acao": "delegar",
            "responsavel": "zelador",
        },
        conexao=conexao,
    )
    assert decisao["ok"] is True

    with conexao.cursor() as cur:
        cur.execute(
            "UPDATE ocorrencias SET status = 'em_andamento' WHERE id = %s",
            (ocorrencia_id,),
        )

    return ocorrencia_id, decisao["registroId"], responsavel_id


def test_aviso_ao_responsavel_no_esquema_real(conexao, condominio):
    ocorrencia_id, _, responsavel_id = delegar_ao_zelador(conexao, condominio)
    dados = {
        "tipo": "ocorrencia_delegada",
        "ocorrenciaId": ocorrencia_id,
        "destinatarioId": responsavel_id,
    }

    aviso = enfileirar_notificacao(dados, conexao=conexao)

    assert aviso["ok"] is True
    assert aviso["status"] == "pendente"
    assert enfileirar_notificacao(dados, conexao=conexao) == aviso

    with conexao.cursor() as cur:
        cur.execute(notificacoes.RESERVAR, (list(notificacoes.DECISOES),))
        assert cur.fetchone() == (aviso["notificacaoId"], responsavel_id, 1)

        cur.execute(notificacoes.BUSCAR_AVISO, (aviso["notificacaoId"],))
        assert cur.fetchone() is not None

    for tipo in ("aviso_enviado", "aviso_falhou"):
        assert registrar_decisao(
            {
                "ocorrenciaId": ocorrencia_id,
                "tipo": tipo,
                "quemDecidiu": "sistema",
                "responsavel": "zelador",
                "nota": "Teste do aviso",
            },
            conexao=conexao,
        )["ok"] is True


@pytest.mark.parametrize(
    "campo, valor",
    [("tipo", "lembrete"), ("status", "lida"), ("responsavel_id", None)],
)
def test_notificacao_invalida_rejeitada(conexao, condominio, campo, valor):
    ocorrencia_id, registro_id, responsavel_id = delegar_ao_zelador(
        conexao, condominio
    )
    linha = {
        "tipo": "ocorrencia_delegada",
        "status": "pendente",
        "responsavel_id": responsavel_id,
        campo: valor,
    }

    with conexao.cursor() as cur:
        with pytest.raises(psycopg2.errors.CheckViolation):
            cur.execute(
                """
                INSERT INTO notificacoes
                    (tipo, status, ocorrencia_id, registro_id, responsavel_id)
                VALUES (%(tipo)s, %(status)s, %(ocorrencia)s, %(registro)s,
                        %(responsavel_id)s)
                """,
                {**linha, "ocorrencia": ocorrencia_id, "registro": registro_id},
            )
