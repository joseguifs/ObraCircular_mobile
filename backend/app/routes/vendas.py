from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.pedido import ConfirmarEntrega, VendaResposta
from app.services.entrega import EntregaService

DbSession = Annotated[Session, Depends(get_db)]

router = APIRouter()


@router.get("", response_model=list[VendaResposta])
def listar_vendas(vendedor_id: Annotated[UUID, Query()], db: DbSession) -> list[VendaResposta]:
    """Vendas pagas do vendedor ("Minhas vendas"), com as entregas pendentes primeiro."""
    return EntregaService(db).listar_vendas(vendedor_id)


@router.post("/{pedido_id}/confirmar-entrega", response_model=VendaResposta)
def confirmar_entrega(pedido_id: UUID, dados: ConfirmarEntrega, db: DbSession) -> VendaResposta:
    """Valida o PIN informado pelo comprador e registra a entrega da venda."""
    return EntregaService(db).confirmar_entrega(pedido_id, dados)
