from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

# Mesmo critério de STATUS_CONTESTACAO_ATIVA em app/models/enums.py.
CONTESTACAO_ATIVA = "status IN ('ABERTA', 'EM_ANALISE', 'AGUARDANDO_VENDEDOR', 'ACEITA')"


class Contestacao(Base):
    """Problema com um pedido pago, comunicado pelo comprador antes do repasse ao vendedor."""

    __tablename__ = "contestacoes"
    __table_args__ = (
        CheckConstraint(
            "motivo IN ('PEDIDO_NAO_RECEBIDO', 'PRODUTO_DANIFICADO', "
            "'QUANTIDADE_INCORRETA', 'PRODUTO_DIFERENTE', 'ENTREGA_PARCIAL', 'OUTRO')",
            name="motivo",
        ),
        CheckConstraint(
            "status IN ('ABERTA', 'EM_ANALISE', 'AGUARDANDO_VENDEDOR', "
            "'ACEITA', 'RECUSADA', 'CANCELADA', 'RESOLVIDA')",
            name="status",
        ),
        CheckConstraint("length(trim(descricao)) BETWEEN 1 AND 5000", name="descricao"),
        # Resolvida = reembolso concluído; recusada ou aceita exige a justificativa do admin.
        CheckConstraint("status <> 'RESOLVIDA' OR reembolsado_em IS NOT NULL", name="reembolsado_em"),
        CheckConstraint(
            "status NOT IN ('ACEITA', 'RECUSADA', 'RESOLVIDA') OR resolucao IS NOT NULL",
            name="resolucao",
        ),
        Index("ix_contestacoes_pedido_id", "pedido_id"),
        Index("ix_contestacoes_comprador_id", "comprador_id"),
        # Uma contestação ativa por pedido, mesmo com aberturas simultâneas.
        Index(
            "uq_contestacoes_uma_ativa_por_pedido",
            "pedido_id",
            unique=True,
            postgresql_where=text(CONTESTACAO_ATIVA),
            sqlite_where=text(CONTESTACAO_ATIVA),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    pedido_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pedidos.id", name="fk_contestacoes_pedido"),
        nullable=False,
    )
    comprador_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("usuarios.id", name="fk_contestacoes_comprador"),
        nullable=False,
    )
    motivo: Mapped[str] = mapped_column(String(40), nullable=False)
    descricao: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, server_default=text("'ABERTA'"))
    # Preenchidos pela análise administrativa.
    resolucao: Mapped[str | None] = mapped_column(Text)
    resolvida_por: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("usuarios.id", name="fk_contestacoes_resolvida_por"),
    )
    resolvida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Reembolso ao comprador de uma contestação aceita, feito pelo admin no Mercado Pago.
    reembolsado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reembolsado_por: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("usuarios.id", name="fk_contestacoes_reembolsado_por"),
    )
    reembolso_observacao: Mapped[str | None] = mapped_column(String(255))
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
