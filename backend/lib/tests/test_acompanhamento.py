"""Busca por celular e fila de avisos H37 com PostgreSQL isolado."""

from lib.acompanhamento import buscar_chamados
from lib.avisos_morador import avisar_morador, enviar_proximo_aviso
from lib.concluir_ocorrencia import concluir_ocorrencia
from lib.registrar_decisao import registrar_decisao


def test_busca_so_celular_do_remetente_e_cinco_mais_recentes(conexao, criar_ocorrencia):
    ids = [criar_ocorrencia() for _ in range(7)]
    outro = criar_ocorrencia()
    fechado = criar_ocorrencia(status="concluida")
    with conexao.cursor() as cur:
        cur.execute("UPDATE ocorrencias SET celular = '11964421447', criada_em = now() + id * interval '1 minute' WHERE id = ANY(%s)", (ids,))
        cur.execute("UPDATE ocorrencias SET celular = '11999999999' WHERE id = %s", (outro,))
        cur.execute("UPDATE ocorrencias SET celular = '11964421447' WHERE id = %s", (fechado,))
    conexao.commit()

    encontrados = buscar_chamados("5511964421447", conexao)
    assert [item["id"] for item in encontrados] == list(reversed(ids[-5:]))
    assert buscar_chamados("5511964421447", conexao, f"TS-{ids[0]:06d}")[0]["id"] == ids[0]
    assert buscar_chamados("5511999999999", conexao, f"TS-{ids[0]:06d}") == []
    assert buscar_chamados("5511964421447", conexao, f"TS-{fechado:06d}") == []
    assert buscar_chamados("5511999999999", conexao)[0]["id"] == outro
    assert buscar_chamados("5511888888888", conexao) == []


def test_assumido_e_resolvido_geram_avisos_sem_alterar_estado_por_falha(conexao, criar_ocorrencia, monkeypatch):
    import lib.avisos_morador as avisos

    oid = criar_ocorrencia()
    with conexao.cursor() as cur:
        cur.execute("UPDATE ocorrencias SET celular = '11964421447' WHERE id = %s", (oid,))
    decisao = registrar_decisao({"tipo": "acao", "ocorrenciaId": oid, "quemDecidiu": "sindico", "acao": "eu_mesmo"}, conexao)
    with conexao.cursor() as cur:
        cur.execute("UPDATE ocorrencias SET status = 'em_andamento' WHERE id = %s", (oid,))
    avisar_morador(conexao, oid, decisao["registroId"], "assumido")
    conclusao = concluir_ocorrencia(oid, conexao, nota="Troquei a lâmpada")
    assert conclusao["ok"]
    conexao.commit()

    with conexao.cursor() as cur:
        cur.execute("SELECT tipo, mensagem FROM avisos_morador WHERE ocorrencia_id = %s ORDER BY id", (oid,))
        mensagens = cur.fetchall()
    assert [tipo for tipo, _ in mensagens] == ["assumido", "resolvido"]
    assert "assumido pelo síndico" in mensagens[0][1]
    assert "Troquei a lâmpada" in mensagens[1][1]

    monkeypatch.setattr(avisos, "enviar_mensagem_whatsapp", lambda _: {"ok": False})
    assert enviar_proximo_aviso(conexao)
    with conexao.cursor() as cur:
        cur.execute("SELECT status FROM ocorrencias WHERE id = %s", (oid,))
        assert cur.fetchone()[0] == "concluida"
        cur.execute("SELECT tentativas, status FROM avisos_morador WHERE ocorrencia_id = %s ORDER BY id", (oid,))
        assert cur.fetchall()[0] == (1, "pendente")
