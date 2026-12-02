from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.contestacao import ContestacaoCriacao, ContestacaoLista, ContestacaoResposta
from app.services.contestacoes import ContestacaoService

DbSession = Annotated[Session, Depends(get_db)]

router = APIRouter()


@router.post(
    "/{pedido_id}/contestacoes",
    response_model=ContestacaoResposta,
    status_code=status.HTTP_201_CREATED,
)
def abrir_contestacao(pedido_id: UUID, dados: ContestacaoCriacao, db: DbSession) -> ContestacaoResposta:
    """Comprador comunica um problema no pedido pago; o repasse ao vendedor fica bloqueado."""
    return ContestacaoService(db).abrir(pedido_id, dados)


@router.get("/{pedido_id}/contestacoes", response_model=ContestacaoLista)
def listar_contestacoes(
    pedido_id: UUID, comprador_id: Annotated[UUID, Query()], db: DbSession
) -> ContestacaoLista:
    """Histórico de contestações do pedido, da mais recente para a mais antiga."""
    return ContestacaoService(db).listar(pedido_id, comprador_id)
