from backend.lib.conexao import conectar
c = conectar()
cur = c.cursor()
cur.execute("SELECT id, nome, email FROM sindicos")
print(cur.fetchall())
