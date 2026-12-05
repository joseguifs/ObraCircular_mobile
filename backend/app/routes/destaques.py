from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.destaque import DestaqueCheckoutCreate, DestaquePreco, DestaqueResposta
from app.services.destaque_anuncio import DestaqueAnuncioService

DbSession = Annotated[Session, Depends(get_db)]

router = APIRouter()


@router.get("/preco", response_model=DestaquePreco)
def consultar_preco(db: DbSession) -> DestaquePreco:
    """Preço e duração do destaque de anúncio."""
    return DestaqueAnuncioService(db).preco()


@router.post("/checkout-pix", response_model=DestaqueResposta, status_code=status.HTTP_201_CREATED)
def criar_checkout_destaque(dados: DestaqueCheckoutCreate, db: DbSession) -> DestaqueResposta:
    """Gera o Pix para o vendedor destacar um anúncio próprio (ou devolve o Pix ainda válido)."""
    return DestaqueAnuncioService(db).criar_checkout(dados)


@router.get("", response_model=list[DestaqueResposta])
def listar_destaques(
    db: DbSession,
    vendedor_id: Annotated[UUID, Query()],
    anuncio_id: Annotated[UUID | None, Query()] = None,
) -> list[DestaqueResposta]:
    """Compras de destaque do vendedor, opcionalmente de um único anúncio."""
    return DestaqueAnuncioService(db).listar(vendedor_id, anuncio_id)


@router.get("/{destaque_id}", response_model=DestaqueResposta)
def obter_destaque(destaque_id: UUID, vendedor_id: Annotated[UUID, Query()], db: DbSession) -> DestaqueResposta:
    return DestaqueAnuncioService(db).obter(destaque_id, vendedor_id)


@router.post("/{destaque_id}/sincronizar", response_model=DestaqueResposta)
def sincronizar_destaque(
    destaque_id: UUID, vendedor_id: Annotated[UUID, Query()], db: DbSession
) -> DestaqueResposta:
    """Consulta o Mercado Pago e atualiza a compra sem depender da chegada do webhook."""
    return DestaqueAnuncioService(db).sincronizar(destaque_id, vendedor_id)


@router.post("/{destaque_id}/simular-pagamento", response_model=DestaqueResposta)
def simular_pagamento_destaque(
    destaque_id: UUID, vendedor_id: Annotated[UUID, Query()], db: DbSession
) -> DestaqueResposta:
    """Modo de demonstração: confirma o Pix simulado e ativa o destaque, sem cobrança real."""
    return DestaqueAnuncioService(db).simular_pagamento(destaque_id, vendedor_id)
