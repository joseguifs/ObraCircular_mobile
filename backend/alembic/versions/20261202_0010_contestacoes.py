"""Cria as contestações abertas pelo comprador em pedidos pagos."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261202_0010"
down_revision = "20261124_0009"
branch_labels = None
depends_on = None

CONTESTACAO_ATIVA = "status IN ('ABERTA', 'EM_ANALISE', 'AGUARDANDO_VENDEDOR', 'ACEITA')"


def upgrade() -> None:
    op.create_table(
        "contestacoes",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("pedido_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("comprador_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("motivo", sa.String(40), nullable=False),
        sa.Column("descricao", sa.Text(), nullable=False),
        sa.Column("status", sa.String(30), server_default=sa.text("'ABERTA'"), nullable=False),
        sa.Column("resolucao", sa.Text(), nullable=True),
        sa.Column("resolvida_por", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resolvida_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "motivo IN ('PEDIDO_NAO_RECEBIDO', 'PRODUTO_DANIFICADO', "
            "'QUANTIDADE_INCORRETA', 'PRODUTO_DIFERENTE', 'ENTREGA_PARCIAL', 'OUTRO')",
            name=op.f("ck_contestacoes_motivo"),
        ),
        sa.CheckConstraint(
            "status IN ('ABERTA', 'EM_ANALISE', 'AGUARDANDO_VENDEDOR', "
            "'ACEITA', 'RECUSADA', 'CANCELADA', 'RESOLVIDA')",
            name=op.f("ck_contestacoes_status"),
        ),
        sa.CheckConstraint(
            "length(trim(descricao)) BETWEEN 1 AND 5000",
            name=op.f("ck_contestacoes_descricao"),
        ),
        sa.ForeignKeyConstraint(["pedido_id"], ["pedidos.id"], name="fk_contestacoes_pedido"),
        sa.ForeignKeyConstraint(["comprador_id"], ["usuarios.id"], name="fk_contestacoes_comprador"),
        sa.ForeignKeyConstraint(["resolvida_por"], ["usuarios.id"], name="fk_contestacoes_resolvida_por"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contestacoes")),
    )
    op.create_index("ix_contestacoes_pedido_id", "contestacoes", ["pedido_id"])
    op.create_index("ix_contestacoes_comprador_id", "contestacoes", ["comprador_id"])
    op.create_index(
        "uq_contestacoes_uma_ativa_por_pedido",
        "contestacoes",
        ["pedido_id"],
        unique=True,
        postgresql_where=sa.text(CONTESTACAO_ATIVA),
    )
    op.execute("""
        CREATE TRIGGER tg_contestacoes_atualizado_em
        BEFORE UPDATE ON contestacoes
        FOR EACH ROW EXECUTE FUNCTION definir_atualizado_em()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS tg_contestacoes_atualizado_em ON contestacoes")
    op.drop_index("uq_contestacoes_uma_ativa_por_pedido", table_name="contestacoes")
    op.drop_index("ix_contestacoes_comprador_id", table_name="contestacoes")
    op.drop_index("ix_contestacoes_pedido_id", table_name="contestacoes")
    op.drop_table("contestacoes")
