"""H19: palavras_risco_sugeridas"""
revision = "h19sugeridas"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None

from alembic import op
import sqlalchemy as sa

def upgrade():
    op.create_table(
        "palavras_risco_sugeridas",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("condominio_id", sa.Integer(), sa.ForeignKey("condominios.id"), nullable=False),
        sa.Column("palavra", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="pendente"),
        sa.Column("sugerida_por", sa.Integer(), sa.ForeignKey("sindicos.id")),
        sa.Column("criada_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("condominio_id", "palavra", name="uq_sugerida_condominio_palavra"),
        sa.CheckConstraint("status IN ('pendente','aprovada','rejeitada')", name="ck_sugerida_status"),
    )

def downgrade():
    op.drop_table("palavras_risco_sugeridas")
