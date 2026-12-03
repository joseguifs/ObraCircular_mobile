"""Adiciona o PIN de entrega dos pedidos pagos."""
from alembic import op
import sqlalchemy as sa

revision = "20261202_0009"
down_revision = "20261124_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Gerado na aprovação do Pix; o vendedor valida o PIN informado pelo comprador na entrega.
    op.add_column("pedidos", sa.Column("pin_entrega", sa.String(6), nullable=True))
    op.add_column("pedidos", sa.Column("tentativas_pin", sa.Integer(), server_default=sa.text("0"), nullable=False))
    op.add_column("pedidos", sa.Column("entregue_em", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(op.f("ck_pedidos_tentativas_pin"), "pedidos", "tentativas_pin >= 0")
    op.create_check_constraint(op.f("ck_pedidos_entregue_em"), "pedidos", "entregue_em IS NULL OR status = 'PAGO'")
    # Pedidos já pagos antes desta versão recebem um PIN para poderem ser entregues.
    op.execute(
        "UPDATE pedidos SET pin_entrega = lpad((floor(random() * 1000000))::int::text, 6, '0') "
        "WHERE status = 'PAGO' AND pin_entrega IS NULL"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_pedidos_entregue_em"), "pedidos", type_="check")
    op.drop_constraint(op.f("ck_pedidos_tentativas_pin"), "pedidos", type_="check")
    op.drop_column("pedidos", "entregue_em")
    op.drop_column("pedidos", "tentativas_pin")
    op.drop_column("pedidos", "pin_entrega")
