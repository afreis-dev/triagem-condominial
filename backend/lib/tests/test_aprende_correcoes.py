import pytest

from lib.aprendizado import (
    ajustar_por_aprendizado,
    buscar_correcoes,
    correcao_parecida,
    semelhanca,
)


def test_semelhanca_entre_0_e_1():
    assert semelhanca("goteira no hall", "goteira no hall") == 1.0
    assert semelhanca("goteira no hall", "portão da garagem travado") == 0.0
    assert 0.0 < semelhanca("goteira no hall do bloco B", "goteira no hall") < 1.0
    assert semelhanca("", "qualquer coisa") == 0.0
    assert semelhanca(None, "qualquer coisa") == 0.0


def test_correcao_parecida_acha_a_do_mesmo_assunto_e_categoria():
    correcoes = [
        {"descricao": "goteira no hall", "categoria": "manutencao", "prioridade_final": "alta", "motivo": "x"},
    ]
    escolhida = correcao_parecida("goteira no hall do bloco B", "manutencao", correcoes)
    assert escolhida is not None
    assert escolhida["prioridade_final"] == "alta"


def test_correcao_de_outra_categoria_nao_conta():
    correcoes = [
        {"descricao": "goteira no hall", "categoria": "convivencia", "prioridade_final": "alta", "motivo": "x"},
    ]
    assert correcao_parecida("goteira no hall do bloco B", "manutencao", correcoes) is None


def test_sem_assunto_parecido_devolve_none():
    correcoes = [
        {"descricao": "portão da garagem travado", "categoria": "manutencao", "prioridade_final": "alta", "motivo": "x"},
    ]
    assert correcao_parecida("barulho no salão de festas", "manutencao", correcoes) is None


def test_no_empate_vale_a_correcao_mais_recente():
    correcoes = [
        {"descricao": "goteira no hall", "categoria": "manutencao", "prioridade_final": "urgente", "motivo": "nova"},
        {"descricao": "goteira no hall", "categoria": "manutencao", "prioridade_final": "alta", "motivo": "antiga"},
    ]
    escolhida = correcao_parecida("goteira no hall", "manutencao", correcoes)
    assert escolhida["prioridade_final"] == "urgente"


def test_ajustar_sem_condominio_nao_muda_nada(monkeypatch):
    chamou = {"buscou": False}

    def nao_deveria(*args, **kwargs):
        chamou["buscou"] = True
        return []

    monkeypatch.setattr("lib.aprendizado.buscar_correcoes", nao_deveria)
    resultado = {"prioridade": "normal", "categoria": "manutencao", "motivo": "original"}
    devolvido = ajustar_por_aprendizado("goteira no hall", resultado, None)
    assert devolvido["prioridade"] == "normal"
    assert chamou["buscou"] is False


def test_ajustar_sobe_a_prioridade_quando_ha_correcao(monkeypatch):
    monkeypatch.setattr(
        "lib.aprendizado.buscar_correcoes",
        lambda condominio_id, conexao=None: [
            {"descricao": "goteira no hall", "categoria": "manutencao", "prioridade_final": "alta", "motivo": "x"},
        ],
    )
    resultado = {"prioridade": "normal", "categoria": "manutencao", "motivo": "original"}
    devolvido = ajustar_por_aprendizado("goteira no hall do bloco B", resultado, condominio_id=1)
    assert devolvido["prioridade"] == "alta"
    assert "histórico de correções" in devolvido["motivo"]


def test_palavras_vazias_nao_criam_falsa_semelhanca():
    correcoes = [
        {"descricao": "vazamento no hall", "categoria": "manutencao", "prioridade_final": "urgente", "motivo": "x"},
    ]
    assert correcao_parecida("lâmpada queimada no hall", "manutencao", correcoes) is None


def test_falha_na_consulta_devolve_a_classificacao_original(monkeypatch):
    def explode(*args, **kwargs):
        raise RuntimeError("banco fora do ar")

    monkeypatch.setattr("lib.aprendizado.buscar_correcoes", explode)
    resultado = {"prioridade": "normal", "categoria": "manutencao", "motivo": "original"}
    devolvido = ajustar_por_aprendizado("goteira no hall", resultado, condominio_id=1)
    assert devolvido == {"prioridade": "normal", "categoria": "manutencao", "motivo": "original"}


class _CursorFake:
    def __init__(self, comandos):
        self.comandos = comandos

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=None):
        self.comandos.append(sql.strip())


class _ConexaoFake:
    def __init__(self):
        self.comandos = []

    def cursor(self):
        return _CursorFake(self.comandos)


def test_falha_com_conexao_compartilhada_desfaz_so_o_savepoint(monkeypatch):
    def explode(*args, **kwargs):
        raise RuntimeError("consulta falhou")

    monkeypatch.setattr("lib.aprendizado.buscar_correcoes", explode)
    conexao = _ConexaoFake()
    resultado = {"prioridade": "normal", "categoria": "manutencao", "motivo": "original"}

    devolvido = ajustar_por_aprendizado("goteira no hall", resultado, 1, conexao)

    assert devolvido["prioridade"] == "normal"
    assert conexao.comandos == ["SAVEPOINT aprendizado", "ROLLBACK TO SAVEPOINT aprendizado"]


def _inserir_ocorrencia(conexao, condominio_id, descricao, categoria, **pessoais):
    with conexao.cursor() as cur:
        cur.execute("SELECT nextval(pg_get_serial_sequence('ocorrencias', 'id'))")
        ocorrencia_id = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO ocorrencias "
            "(id, protocolo, condominio_id, origem, nome, apartamento, celular, descricao, categoria, prioridade, status) "
            "VALUES (%s, %s, %s, 'morador', %s, %s, %s, %s, %s, 'normal', 'nova')",
            (
                ocorrencia_id,
                f"TS-{ocorrencia_id:06d}",
                condominio_id,
                pessoais.get("nome"),
                pessoais.get("apartamento"),
                pessoais.get("celular"),
                descricao,
                categoria,
            ),
        )
    conexao.commit()
    return ocorrencia_id


def _corrigir_prioridade(conexao, ocorrencia_id, prioridade_final):
    with conexao.cursor() as cur:
        cur.execute(
            "INSERT INTO registros_decisao "
            "(ocorrencia_id, tipo, quem_decidiu, prioridade_sugerida, prioridade_final, motivo) "
            "VALUES (%s, 'prioridade_alterada', 'sindico', 'normal', %s, 'o síndico subiu a prioridade')",
            (ocorrencia_id, prioridade_final),
        )
    conexao.commit()


def _outro_condominio(conexao, sindico):
    with conexao.cursor() as cur:
        cur.execute(
            "INSERT INTO condominios (identificador, nome, bairro, sindico_id) "
            "VALUES ('vista-verde', 'Residencial Vista Verde', 'Casa Forte', %s) RETURNING id",
            (sindico,),
        )
        condominio_id = cur.fetchone()[0]
    conexao.commit()
    return condominio_id


def test_buscar_correcoes_nao_traz_dados_pessoais(conexao, condominio):
    ocorrencia = _inserir_ocorrencia(
        conexao, condominio, "goteira no hall", "manutencao",
        nome="Marina", apartamento="302", celular="81999990000",
    )
    _corrigir_prioridade(conexao, ocorrencia, "alta")

    correcoes = buscar_correcoes(condominio, conexao)

    assert len(correcoes) == 1
    assert set(correcoes[0]) == {"descricao", "categoria", "prioridade_final", "motivo"}
    assert correcoes[0]["descricao"] == "goteira no hall"
    assert correcoes[0]["prioridade_final"] == "alta"
    for proibido in ("nome", "apartamento", "celular"):
        assert proibido not in correcoes[0]


def test_correcao_vale_so_no_condominio_onde_nasceu(conexao, condominio, sindico):
    outro = _outro_condominio(conexao, sindico)
    ocorrencia = _inserir_ocorrencia(conexao, condominio, "goteira no hall", "manutencao")
    _corrigir_prioridade(conexao, ocorrencia, "alta")

    assert len(buscar_correcoes(condominio, conexao)) == 1
    assert buscar_correcoes(outro, conexao) == []


def test_classificacao_sobe_para_alta_com_correcao_do_condominio(conexao, condominio):
    ocorrencia = _inserir_ocorrencia(conexao, condominio, "goteira no hall", "manutencao")
    _corrigir_prioridade(conexao, ocorrencia, "alta")

    resultado = {"prioridade": "normal", "categoria": "manutencao", "motivo": "sugestão da IA"}
    devolvido = ajustar_por_aprendizado("goteira no hall do bloco B", resultado, condominio, conexao)

    assert devolvido["prioridade"] == "alta"
