from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.schemas.pedido import CobrancaPix


class DestaquePreco(BaseModel):
    """Preço e duração atuais do destaque (configurados no backend)."""

    valor: Decimal
    duracao_dias: int
    moeda: str = "BRL"
    # Pagamento de demonstração: nenhuma cobrança real é feita.
    simulado: bool = False


class DestaqueCheckoutCreate(BaseModel):
    """O vendedor pede o Pix para destacar um anúncio próprio."""

    anuncio_id: UUID
    vendedor_id: UUID

    model_config = ConfigDict(extra="forbid")


class DestaqueResposta(BaseModel):
    id: UUID
    anuncio_id: UUID
    vendedor_id: UUID
    titulo_anuncio: str
    valor: Decimal
    duracao_dias: int
    status: str
    status_pagamento: str
    metodo: str | None
    criado_em: datetime
    pagamento_expira_em: datetime
    aprovado_em: datetime | None
    inicia_em: datetime | None
    expira_em: datetime | None
    cancelado_em: datetime | None
    # Fim do destaque vigente do anúncio, somando todas as compras aprovadas.
    anuncio_destaque_ate: datetime | None
    # Presente apenas enquanto a compra aguarda o Pix.
    pix: CobrancaPix | None = None
    # Compra de demonstração: o Pix não vale e o pagamento é confirmado pelo app.
    simulado: bool = False
