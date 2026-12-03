from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import MotivoContestacao, StatusContestacao


class ContestacaoCriacao(BaseModel):
    """Abertura de contestação pelo comprador; o status é definido pelo backend."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    # O app ainda não tem login com token: o comprador se identifica como em "Meus pedidos".
    comprador_id: UUID
    motivo: MotivoContestacao
    descricao: str = Field(min_length=1, max_length=5000)


class ContestacaoResposta(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pedido_id: UUID
    comprador_id: UUID
    motivo: MotivoContestacao
    descricao: str
    status: StatusContestacao
    resolucao: str | None
    resolvida_em: datetime | None
    criado_em: datetime
    atualizado_em: datetime


class ContestacaoLista(BaseModel):
    items: list[ContestacaoResposta]
    total: int
