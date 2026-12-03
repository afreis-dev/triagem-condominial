"""cria mensagens recebidas do WhatsApp

Revision ID: b7e83d2a91c4
Revises: a1b2c3d4e5f6
"""

from alembic import op
import sqlalchemy as sa


revision = "b7e83d2a91c4"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mensagens_whatsapp",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("instancia", sa.Text(), nullable=False),
        sa.Column("mensagem_id", sa.Text(), nullable=False),
        sa.Column("whatsapp_id", sa.Text(), nullable=False),
        sa.Column("tipo", sa.Text(), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="pendente"),
        sa.Column("recebida_em", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("instancia", "mensagem_id", name="uq_mensagens_whatsapp_instancia_mensagem"),
    )


def downgrade():
    op.drop_table("mensagens_whatsapp")
