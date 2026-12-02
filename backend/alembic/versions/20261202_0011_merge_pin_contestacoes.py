"""Une as migrations do PIN de entrega e das contestações e permite reembolsar pedidos entregues.

As features de PIN de entrega (20261202_0009) e de contestação (20261202_0010)
partiram do mesmo ponto, deixando duas pontas no Alembic. Esta migration as une
sem reescrever migrations já aplicadas.

A restrição ck_pedidos_entregue_em só aceitava entregue_em em pedidos PAGO, o que
impedia reembolsar um pedido já entregue: justamente o caso de uma contestação
aceita, e também o de um reembolso informado pelo webhook do Mercado Pago.
"""
from alembic import op

revision = "20261202_0011"
down_revision = ("20261202_0009", "20261202_0010")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(op.f("ck_pedidos_entregue_em"), "pedidos", type_="check")
    op.create_check_constraint(
        op.f("ck_pedidos_entregue_em"),
        "pedidos",
        "entregue_em IS NULL OR status IN ('PAGO', 'REEMBOLSADO')",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_pedidos_entregue_em"), "pedidos", type_="check")
    # A regra anterior não representa pedido entregue e depois reembolsado: perde-se a data da entrega.
    op.execute("UPDATE pedidos SET entregue_em = NULL WHERE entregue_em IS NOT NULL AND status <> 'PAGO'")
    op.create_check_constraint(op.f("ck_pedidos_entregue_em"), "pedidos", "entregue_em IS NULL OR status = 'PAGO'")
