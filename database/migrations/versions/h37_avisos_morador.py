"""H37: fila independente para os dois avisos ao morador.

Revision ID: h37avisosmorador
Revises: h24h21merge
"""

from alembic import op
import sqlalchemy as sa


revision = "h37avisosmorador"
down_revision = "h24h21merge"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "avisos_morador",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("ocorrencia_id", sa.Integer(), sa.ForeignKey("ocorrencias.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("registro_id", sa.Integer(), sa.ForeignKey("registros_decisao.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("tipo", sa.Text(), nullable=False),
        sa.Column("celular", sa.Text(), nullable=False),
        sa.Column("mensagem", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="pendente"),
        sa.Column("tentativas", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("enviar_apos", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("ultimo_erro", sa.Text(), nullable=True),
        sa.UniqueConstraint("ocorrencia_id", "tipo", name="uq_avisos_morador_ocorrencia_tipo"),
        sa.CheckConstraint("tipo IN ('assumido', 'resolvido')", name="ck_avisos_morador_tipo"),
        sa.CheckConstraint("status IN ('pendente', 'enviada', 'falhou')", name="ck_avisos_morador_status"),
    )
    op.create_index("ix_avisos_morador_pendentes", "avisos_morador", ["status", "enviar_apos"])


def downgrade():
    op.drop_index("ix_avisos_morador_pendentes", table_name="avisos_morador")
    op.drop_table("avisos_morador")
