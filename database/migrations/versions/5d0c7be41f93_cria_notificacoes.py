"""cria as notificações e libera os avisos no histórico

Revision ID: 5d0c7be41f93
Revises: b7e83d2a91c4
"""

from alembic import op
import sqlalchemy as sa


revision = "5d0c7be41f93"
down_revision = "b7e83d2a91c4"
branch_labels = None
depends_on = None

TIPOS = (
    "'entrada', 'prioridade_confirmada', 'prioridade_alterada', 'acao', 'conclusao', "
    "'aprovacao_lote', 'desfazer_aprovacao_lote'"
)


def upgrade():
    op.drop_constraint("ck_registros_tipo", "registros_decisao", type_="check")
    op.create_check_constraint(
        "ck_registros_tipo", "registros_decisao", f"tipo IN ({TIPOS}, 'aviso_enviado', 'aviso_falhou')",
    )
    op.add_column("responsaveis", sa.Column("celular_apresentado", sa.Text(), nullable=True))
    op.create_table(
        "notificacoes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tipo", sa.Text(), nullable=False),
        sa.Column("ocorrencia_id", sa.Integer(), sa.ForeignKey("ocorrencias.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("registro_id", sa.Integer(), sa.ForeignKey("registros_decisao.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("responsavel_id", sa.Integer(), sa.ForeignKey("responsaveis.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="pendente"),
        sa.Column("tentativas", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ultimo_erro", sa.Text(), nullable=True),
        sa.Column("criada_em", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("enviar_apos", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("registro_id", name="uq_notificacoes_registro"),
        sa.CheckConstraint("tipo IN ('nova_urgencia', 'ocorrencia_delegada', 'aprovacao_lote')", name="ck_notificacoes_tipo"),
        sa.CheckConstraint("status IN ('pendente', 'enviada', 'falhou', 'cancelada')", name="ck_notificacoes_status"),
        sa.CheckConstraint("tipo = 'nova_urgencia' OR responsavel_id IS NOT NULL", name="ck_notificacoes_responsavel"),
    )


def downgrade():
    op.drop_table("notificacoes")
    op.drop_column("responsaveis", "celular_apresentado")
    op.drop_constraint("ck_registros_tipo", "registros_decisao", type_="check")
    op.create_check_constraint(
        "ck_registros_tipo", "registros_decisao", f"tipo IN ({TIPOS})", postgresql_not_valid=True,
    )
