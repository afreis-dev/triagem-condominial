from lib import ocorrencias_chat
from lib.ocorrencias_chat import (
    buscar_condominio,
    criar_ocorrencia_por_chat,
    resolver_condominio,
    _telefone_do_whatsapp,
)


class _CursorFake:
    def __init__(self, conexao):
        self.conexao = conexao

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=None):
        self.conexao.comandos.append(sql.strip())
        if self.conexao.falhar and sql.strip().startswith("SELECT"):
            raise RuntimeError("consulta falhou")

    def fetchone(self):
        return (self.conexao.id_fake,) if self.conexao.id_fake is not None else None


class _ConexaoFake:
    def __init__(self, id_fake=None, falhar=False):
        self.id_fake = id_fake
        self.falhar = falhar
        self.comandos = []

    def cursor(self):
        return _CursorFake(self)


def test_normaliza_o_celular_tirando_o_55():
    assert _telefone_do_whatsapp("5511999991234") == "11999991234"
    assert _telefone_do_whatsapp("11999991234") == "11999991234"
    assert _telefone_do_whatsapp("+55 (11) 99999-1234") == "11999991234"
    assert _telefone_do_whatsapp("55999991234") == "55999991234"
    assert _telefone_do_whatsapp("123") is None
    assert _telefone_do_whatsapp(None) is None


def test_sem_telefone_valido_devolve_erro_e_nao_grava(monkeypatch):
    chamou = []
    monkeypatch.setattr(ocorrencias_chat, "salvar_ocorrencia", lambda *a, **k: chamou.append(1))
    resultado = criar_ocorrencia_por_chat({"condominioId": 1, "whatsappId": "grupo-123", "descricao": "goteira"})
    assert resultado["ok"] is False
    assert "celular" in resultado["erros"]
    assert chamou == []


def test_monta_os_dados_e_reusa_salvar_ocorrencia(monkeypatch):
    vistos = {}

    def fake(dados, conexao=None, confirmar=False):
        vistos["dados"] = dados
        return {"ok": True, "ocorrenciaId": 1, "protocolo": "TS-000001"}

    monkeypatch.setattr(ocorrencias_chat, "salvar_ocorrencia", fake)
    resultado = criar_ocorrencia_por_chat(
        {"condominioId": 7, "whatsappId": "5511999991234", "descricao": "goteira no hall", "local": "hall"}
    )
    assert resultado["protocolo"] == "TS-000001"
    assert vistos["dados"]["celular"] == "11999991234"
    assert vistos["dados"]["origem"] == "morador"
    assert vistos["dados"]["condominioId"] == 7


def test_buscar_sem_referencia_nao_sugere():
    assert buscar_condominio("") == {"id": None, "sugestoes": []}
    assert buscar_condominio(None) == {"id": None, "sugestoes": []}


def test_buscar_por_codigo_exato_usa_resolver(monkeypatch):
    monkeypatch.setattr(ocorrencias_chat, "resolver_condominio", lambda ref, conexao=None: 7)
    assert buscar_condominio("VV-01") == {"id": 7, "sugestoes": []}


def test_buscar_por_nome_sugere_ate_tres_parecidos(monkeypatch):
    monkeypatch.setattr(ocorrencias_chat, "resolver_condominio", lambda ref, conexao=None: None)
    monkeypatch.setattr(ocorrencias_chat, "_condominios", lambda conexao: [
        (1, "Residencial Aurora", "Centro"),
        (2, "Residencial Aura", "Jardim"),
        (3, "Edifício Sol", "Centro"),
        (4, "Mata Verde", "Vila"),
    ])
    resultado = buscar_condominio("residencial aurra")
    assert resultado["id"] is None
    nomes = [s["nome"] for s in resultado["sugestoes"]]
    assert "Residencial Aurora" in nomes
    assert "Mata Verde" not in nomes
    assert len(resultado["sugestoes"]) <= 3


def test_resolver_sem_identificador_nao_consulta():
    assert resolver_condominio(None) is None
    assert resolver_condominio("") is None


def test_resolver_com_conexao_compartilhada_usa_savepoint():
    conexao = _ConexaoFake(id_fake=7)
    assert resolver_condominio("vista-verde", conexao) == 7
    assert conexao.comandos[0] == "SAVEPOINT resolver_condominio"
    assert conexao.comandos[-1] == "RELEASE SAVEPOINT resolver_condominio"


def test_resolver_falha_desfaz_so_o_savepoint():
    conexao = _ConexaoFake(falhar=True)
    assert resolver_condominio("vista-verde", conexao) is None
    assert conexao.comandos[0] == "SAVEPOINT resolver_condominio"
    assert conexao.comandos[-1] == "ROLLBACK TO SAVEPOINT resolver_condominio"
    assert not any(c.startswith("RELEASE") for c in conexao.comandos)


def test_abre_de_verdade_reusando_salvar_ocorrencia(conexao, condominio):
    resultado = criar_ocorrencia_por_chat(
        {"condominioId": condominio, "whatsappId": "5511999991234", "descricao": "goteira no hall", "local": "hall"},
        conexao,
    )
    assert resultado["ok"] is True
    assert resultado["protocolo"].startswith("TS-")
