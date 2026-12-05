from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

# Prefixo do `external_reference` enviado ao Mercado Pago (o mesmo da versão web).
# Diferencia a compra de destaque de um pedido, cujo `external_reference` é o UUID do pedido.
REFERENCIA_DESTAQUE = "destaque:"


class DestaqueAnuncio(Base):
    """Compra de destaque de um anúncio, paga pelo vendedor com Pix à Obra Circular."""

    __tablename__ = "destaques_anuncio"
    __table_args__ = (
        CheckConstraint("provedor IN ('MERCADO_PAGO')", name="provedor"),
        CheckConstraint("valor > 0", name="valor"),
        CheckConstraint("duracao_dias > 0", name="duracao"),
        CheckConstraint(
            "status IN ('AGUARDANDO_PAGAMENTO', 'ATIVO', 'CANCELADO', 'REEMBOLSADO')",
            name="status",
        ),
        CheckConstraint(
            "status_pagamento IN ('CRIADO', 'PENDENTE', 'EM_PROCESSAMENTO', 'APROVADO', "
            "'RECUSADO', 'CANCELADO', 'REEMBOLSADO')",
            name="status_pagamento",
        ),
        CheckConstraint(
            "metodo IS NULL OR metodo IN "
            "('PIX', 'CARTAO_CREDITO', 'CARTAO_DEBITO', 'BOLETO', 'SALDO_MERCADO_PAGO', 'OUTRO')",
            name="metodo",
        ),
        CheckConstraint(
            "(status <> 'ATIVO') OR (aprovado_em IS NOT NULL AND inicia_em IS NOT NULL "
            "AND expira_em IS NOT NULL AND expira_em > inicia_em)",
            name="periodo",
        ),
        Index("ix_destaques_anuncio_anuncio_id", "anuncio_id"),
        Index("ix_destaques_anuncio_vendedor_id", "vendedor_id"),
        # No máximo uma compra aguardando o Pix por anúncio.
        Index(
            "uq_destaques_anuncio_um_pendente",
            "anuncio_id",
            unique=True,
            postgresql_where=text("status = 'AGUARDANDO_PAGAMENTO'"),
            sqlite_where=text("status = 'AGUARDANDO_PAGAMENTO'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    anuncio_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("anuncios.id", name="fk_destaques_anuncio_anuncio"),
        nullable=False,
    )
    vendedor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("usuarios.id", name="fk_destaques_anuncio_vendedor"),
        nullable=False,
    )
    # Valor e duração congelados na compra.
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    duracao_dias: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, server_default=text("'AGUARDANDO_PAGAMENTO'"))
    provedor: Mapped[str] = mapped_column(String(30), nullable=False, server_default=text("'MERCADO_PAGO'"))
    pagamento_externo_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    # Código "copia e cola", imagem PNG em base64 e página do Pix devolvidos pelo Mercado Pago.
    qr_code: Mapped[str | None] = mapped_column(Text)
    qr_code_base64: Mapped[str | None] = mapped_column(Text)
    ticket_url: Mapped[str | None] = mapped_column(Text)
    status_pagamento: Mapped[str] = mapped_column(String(30), nullable=False, server_default=text("'CRIADO'"))
    status_detalhe: Mapped[str | None] = mapped_column(String(100))
    metodo: Mapped[str | None] = mapped_column(String(30))
    # Validade do QR code; depois dela a compra é cancelada e outra pode ser iniciada.
    pagamento_expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Período do destaque comprado (começa ao fim de um destaque vigente).
    inicia_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expira_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
