"""cria conversas do chatbot do WhatsApp

Revision ID: f1a2b3c4d5e6
Revises: b7e83d2a91c4
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "f1a2b3c4d5e6"
down_revision = "b7e83d2a91c4"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "conversas",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("instancia", sa.Text(), nullable=False),
        sa.Column("whatsapp_id", sa.Text(), nullable=False),
        sa.Column("estado", postgresql.JSONB(), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("instancia", "whatsapp_id", name="uq_conversas_instancia_whatsapp"),
    )


def downgrade():
    op.drop_table("conversas")
