"""Registra o reembolso das contestações aceitas pelo admin."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261202_0012"
down_revision = "20261202_0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("contestacoes", sa.Column("reembolsado_em", sa.DateTime(timezone=True), nullable=True))
    op.add_column("contestacoes", sa.Column("reembolsado_por", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("contestacoes", sa.Column("reembolso_observacao", sa.String(255), nullable=True))
    op.create_foreign_key(
        "fk_contestacoes_reembolsado_por", "contestacoes", "usuarios", ["reembolsado_por"], ["id"]
    )
    op.create_check_constraint(
        op.f("ck_contestacoes_reembolsado_em"),
        "contestacoes",
        "status <> 'RESOLVIDA' OR reembolsado_em IS NOT NULL",
    )
    op.create_check_constraint(
        op.f("ck_contestacoes_resolucao"),
        "contestacoes",
        "status NOT IN ('ACEITA', 'RECUSADA', 'RESOLVIDA') OR resolucao IS NOT NULL",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_contestacoes_resolucao"), "contestacoes", type_="check")
    op.drop_constraint(op.f("ck_contestacoes_reembolsado_em"), "contestacoes", type_="check")
    op.drop_constraint("fk_contestacoes_reembolsado_por", "contestacoes", type_="foreignkey")
    op.drop_column("contestacoes", "reembolso_observacao")
    op.drop_column("contestacoes", "reembolsado_por")
    op.drop_column("contestacoes", "reembolsado_em")
