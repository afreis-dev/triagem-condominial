from lib.conversas import carregar_conversa, salvar_conversa


class _CursorFake:
    def __init__(self, conexao):
        self.conexao = conexao

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=None):
        self.conexao.sql.append(sql.strip())
        self.conexao.params.append(params)

    def fetchone(self):
        return self.conexao.linha


class _ConexaoFake:
    def __init__(self, linha=None):
        self.linha = linha
        self.sql = []
        self.params = []

    def cursor(self):
        return _CursorFake(self)


def test_carregar_devolve_o_estado_salvo():
    conexao = _ConexaoFake(linha=({"nome": "aguardando_local"},))
    assert carregar_conversa("triagem", "5511999999999", conexao) == {"nome": "aguardando_local"}


def test_carregar_sem_registro_devolve_none():
    conexao = _ConexaoFake(linha=None)
    assert carregar_conversa("triagem", "5511999999999", conexao) is None


def test_salvar_faz_upsert_por_instancia_e_whatsapp():
    conexao = _ConexaoFake()
    salvar_conversa("triagem", "5511999999999", {"nome": "concluido"}, conexao)
    assert "ON CONFLICT" in conexao.sql[0]
    assert conexao.params[0][0] == "triagem"
    assert conexao.params[0][1] == "5511999999999"
