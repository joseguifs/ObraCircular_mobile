"""Cria a tabela de fotos dos anúncios (mesma estrutura da versão web)."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261202_0013"
down_revision = "20261202_0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "anuncio_imagens",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("anuncio_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chave_objeto", sa.Text(), nullable=False),
        sa.Column("nome_original", sa.String(255), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("tamanho_bytes", sa.Integer(), nullable=False),
        sa.Column("ordem", sa.SmallInteger(), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("tamanho_bytes > 0", name=op.f("ck_anuncio_imagens_tamanho")),
        sa.CheckConstraint("ordem >= 0", name=op.f("ck_anuncio_imagens_ordem")),
        sa.ForeignKeyConstraint(
            ["anuncio_id"], ["anuncios.id"], name="fk_anuncio_imagens_anuncio", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_anuncio_imagens")),
        sa.UniqueConstraint("chave_objeto", name="uq_anuncio_imagens_chave_objeto"),
        sa.UniqueConstraint("anuncio_id", "ordem", name="uq_anuncio_imagens_anuncio_ordem"),
    )
    op.create_index("ix_anuncio_imagens_anuncio_id", "anuncio_imagens", ["anuncio_id"])


def downgrade() -> None:
    op.drop_index("ix_anuncio_imagens_anuncio_id", table_name="anuncio_imagens")
    op.drop_table("anuncio_imagens")
