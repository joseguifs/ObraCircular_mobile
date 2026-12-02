from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CheckoutPixCreate(BaseModel):
    """Inicia a compra de um anúncio gerando uma cobrança Pix no Mercado Pago."""

    anuncio_id: UUID
    comprador_id: UUID

    model_config = ConfigDict(extra="forbid")


class CobrancaPix(BaseModel):
    """Dados para o comprador pagar em qualquer banco."""

    qr_code: str
    qr_code_base64: str | None
    ticket_url: str | None
    expira_em: datetime


class PagamentoResumo(BaseModel):
    id: UUID
    status: str
    metodo: str | None
    status_detalhe: str | None
    pagamento_externo_id: str | None
    aprovado_em: datetime | None

    model_config = ConfigDict(from_attributes=True)


class PedidoResposta(BaseModel):
    id: UUID
    anuncio_id: UUID
    comprador_id: UUID
    titulo: str
    quantidade: Decimal
    unidade: str
    valor_total: Decimal
    status: str
    criado_em: datetime
    expira_em: datetime
    pago_em: datetime | None
    cancelado_em: datetime | None
    # Presente apenas enquanto o pedido aguarda o Pix.
    pix: CobrancaPix | None = None
    # PIN que o comprador informa ao vendedor na entrega; presente apenas enquanto
    # o pedido está pago e a entrega ainda não foi confirmada.
    pin_entrega: str | None = None
    entregue_em: datetime | None = None
    pagamento: PagamentoResumo | None = None
    # Contestação: prazo contado da entrega (nulo antes dela); o backend valida na abertura.
    prazo_contestacao_em: datetime | None = None
    contestacao_ativa: bool = False
    pode_contestar: bool = False


class ConfirmarEntrega(BaseModel):
    """PIN informado pelo comprador e digitado pelo vendedor no momento da entrega."""

    vendedor_id: UUID
    pin: str = Field(pattern=r"^[0-9]{6}$")

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class VendaResposta(BaseModel):
    """Venda paga vista pelo vendedor. Nunca expõe o PIN de entrega."""

    id: UUID
    anuncio_id: UUID
    comprador_id: UUID
    comprador_nome: str
    titulo: str
    quantidade: Decimal
    unidade: str
    valor_total: Decimal
    status: str
    pago_em: datetime | None
    entregue_em: datetime | None
    tentativas_restantes: int
    # O comprador contestou a venda: o repasse fica bloqueado até a análise.
    contestacao_ativa: bool = False
