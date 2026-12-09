from backend.lib.conexao import conectar
c = conectar()
cur = c.cursor()
cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY 1")
print(cur.fetchall())
cur.execute("SELECT version_num FROM alembic_version")
print("versao atual:", cur.fetchone())
