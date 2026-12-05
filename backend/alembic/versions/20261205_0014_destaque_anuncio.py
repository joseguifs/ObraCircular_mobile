"""Cria o destaque pago de anúncios (como na versão web, pago com Pix)."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261205_0014"
down_revision = "20261202_0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("anuncios", sa.Column("destaque_ate", sa.DateTime(timezone=True), nullable=True))
    op.create_index(
        "ix_anuncios_destaque_ate",
        "anuncios",
        ["destaque_ate"],
        postgresql_where=sa.text("destaque_ate IS NOT NULL AND deletado_em IS NULL"),
    )

    op.create_table(
        "destaques_anuncio",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("anuncio_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("vendedor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("valor", sa.Numeric(12, 2), nullable=False),
        sa.Column("duracao_dias", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(30), server_default=sa.text("'AGUARDANDO_PAGAMENTO'"), nullable=False),
        sa.Column("provedor", sa.String(30), server_default=sa.text("'MERCADO_PAGO'"), nullable=False),
        sa.Column("pagamento_externo_id", sa.String(255), nullable=True),
        sa.Column("qr_code", sa.Text(), nullable=True),
        sa.Column("qr_code_base64", sa.Text(), nullable=True),
        sa.Column("ticket_url", sa.Text(), nullable=True),
        sa.Column("status_pagamento", sa.String(30), server_default=sa.text("'CRIADO'"), nullable=False),
        sa.Column("status_detalhe", sa.String(100), nullable=True),
        sa.Column("metodo", sa.String(30), nullable=True),
        sa.Column("pagamento_expira_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("aprovado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("inicia_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expira_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("provedor IN ('MERCADO_PAGO')", name=op.f("ck_destaques_anuncio_provedor")),
        sa.CheckConstraint("valor > 0", name=op.f("ck_destaques_anuncio_valor")),
        sa.CheckConstraint("duracao_dias > 0", name=op.f("ck_destaques_anuncio_duracao")),
        sa.CheckConstraint(
            "status IN ('AGUARDANDO_PAGAMENTO', 'ATIVO', 'CANCELADO', 'REEMBOLSADO')",
            name=op.f("ck_destaques_anuncio_status"),
        ),
        sa.CheckConstraint(
            "status_pagamento IN ('CRIADO', 'PENDENTE', 'EM_PROCESSAMENTO', 'APROVADO', "
            "'RECUSADO', 'CANCELADO', 'REEMBOLSADO')",
            name=op.f("ck_destaques_anuncio_status_pagamento"),
        ),
        sa.CheckConstraint(
            "metodo IS NULL OR metodo IN "
            "('PIX', 'CARTAO_CREDITO', 'CARTAO_DEBITO', 'BOLETO', 'SALDO_MERCADO_PAGO', 'OUTRO')",
            name=op.f("ck_destaques_anuncio_metodo"),
        ),
        sa.CheckConstraint(
            "(status <> 'ATIVO') OR (aprovado_em IS NOT NULL AND inicia_em IS NOT NULL "
            "AND expira_em IS NOT NULL AND expira_em > inicia_em)",
            name=op.f("ck_destaques_anuncio_periodo"),
        ),
        sa.ForeignKeyConstraint(["anuncio_id"], ["anuncios.id"], name="fk_destaques_anuncio_anuncio"),
        sa.ForeignKeyConstraint(["vendedor_id"], ["usuarios.id"], name="fk_destaques_anuncio_vendedor"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_destaques_anuncio")),
        sa.UniqueConstraint("pagamento_externo_id", name=op.f("uq_destaques_anuncio_pagamento_externo_id")),
    )
    op.create_index("ix_destaques_anuncio_anuncio_id", "destaques_anuncio", ["anuncio_id"])
    op.create_index("ix_destaques_anuncio_vendedor_id", "destaques_anuncio", ["vendedor_id"])
    op.create_index(
        "uq_destaques_anuncio_um_pendente",
        "destaques_anuncio",
        ["anuncio_id"],
        unique=True,
        postgresql_where=sa.text("status = 'AGUARDANDO_PAGAMENTO'"),
    )


def downgrade() -> None:
    op.drop_index("uq_destaques_anuncio_um_pendente", table_name="destaques_anuncio")
    op.drop_index("ix_destaques_anuncio_vendedor_id", table_name="destaques_anuncio")
    op.drop_index("ix_destaques_anuncio_anuncio_id", table_name="destaques_anuncio")
    op.drop_table("destaques_anuncio")
    op.drop_index("ix_anuncios_destaque_ate", table_name="anuncios")
    op.drop_column("anuncios", "destaque_ate")
