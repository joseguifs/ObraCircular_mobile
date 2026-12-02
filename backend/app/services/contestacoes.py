"""Abertura e consulta de contestações pelo comprador.

Regras da versão web: o prazo conta a partir da confirmação da entrega por PIN.
Diferente da web, o app também aceita contestar um pedido pago ainda não entregue
(ex.: "não recebi o pedido"), sem prazo, porque o repasse ao vendedor não espera a
entrega. Em todos os casos o valor não pode ter sido repassado ainda. Uma
contestação ativa bloqueia o repasse manual no painel admin.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterable
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.contestacao import Contestacao
from app.models.enums import (
    STATUS_CONTESTACAO_ATIVA,
    StatusContestacao,
    StatusPedido,
    StatusRepasse,
    StatusUsuario,
)
from app.models.pedido import Pedido
from app.models.repasse import Repasse
from app.models.usuario import Usuario
from app.schemas.contestacao import ContestacaoCriacao, ContestacaoLista, ContestacaoResposta

MENSAGEM_ATIVA = "Já existe uma contestação em andamento para este pedido."


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _com_fuso(valor: datetime) -> datetime:
    # O SQLite dos testes devolve datas sem fuso; o PostgreSQL devolve em UTC.
    return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)


@dataclass(frozen=True)
class SituacaoContestacao:
    """O que o app precisa saber para oferecer (ou não) a abertura."""

    prazo_em: datetime | None
    ativa: bool
    pode_contestar: bool


def prazo_contestacao(pedido: Pedido, settings: Settings) -> datetime | None:
    """Fim do prazo, contado da entrega; None enquanto a entrega não foi confirmada."""
    if pedido.entregue_em is None:
        return None
    return _com_fuso(pedido.entregue_em) + timedelta(days=settings.contestacao_prazo_dias)


def dentro_do_prazo(pedido: Pedido, settings: Settings, agora: datetime) -> bool:
    # O instante exato do fim do prazo ainda é aceito.
    prazo = prazo_contestacao(pedido, settings)
    return pedido.status == StatusPedido.PAGO and (prazo is None or agora <= prazo)


def pedidos_com_contestacao_ativa(db: Session, pedido_ids: Iterable[UUID]) -> set[UUID]:
    ids = list(pedido_ids)
    if not ids:
        return set()
    return set(
        db.scalars(
            select(Contestacao.pedido_id).where(
                Contestacao.pedido_id.in_(ids),
                Contestacao.status.in_(STATUS_CONTESTACAO_ATIVA),
            )
        )
    )


def situacoes_contestacao(
    db: Session, pedidos: list[Pedido], settings: Settings | None = None
) -> dict[UUID, SituacaoContestacao]:
    """Situação de vários pedidos com duas consultas, para a lista de "Meus pedidos"."""

    settings = settings or get_settings()
    ids = [pedido.id for pedido in pedidos]
    ativas = pedidos_com_contestacao_ativa(db, ids)
    repassados = set(
        db.scalars(
            select(Repasse.pedido_id).where(Repasse.pedido_id.in_(ids), Repasse.status == StatusRepasse.PAGO)
        )
    ) if ids else set()
    agora = _agora()

    situacoes = {}
    for pedido in pedidos:
        ativa = pedido.id in ativas
        situacoes[pedido.id] = SituacaoContestacao(
            prazo_em=prazo_contestacao(pedido, settings) if pedido.status == StatusPedido.PAGO else None,
            ativa=ativa,
            pode_contestar=dentro_do_prazo(pedido, settings, agora) and not ativa and pedido.id not in repassados,
        )
    return situacoes


def resolver_contestacao_reembolsada(
    db: Session,
    pedido_id: UUID,
    agora: datetime,
    *,
    admin_id: UUID | None = None,
    observacao: str | None = None,
) -> None:
    """Conclui a contestação aceita do pedido quando o reembolso ao comprador é registrado."""
    contestacao = db.scalar(
        select(Contestacao).where(
            Contestacao.pedido_id == pedido_id, Contestacao.status == StatusContestacao.ACEITA
        )
    )
    if contestacao is None:
        return
    contestacao.status = StatusContestacao.RESOLVIDA
    contestacao.reembolsado_em = agora
    contestacao.reembolsado_por = admin_id
    contestacao.reembolso_observacao = observacao or (
        None if admin_id else "Reembolso confirmado pelo Mercado Pago."
    )


class ContestacaoService:
    def __init__(self, db: Session, *, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()

    def _recusar(self, codigo: int, mensagem: str) -> HTTPException:
        # Libera o bloqueio do pedido antes de responder.
        self.db.rollback()
        return HTTPException(status_code=codigo, detail=mensagem)

    def _pedido_do_comprador(self, pedido_id: UUID, comprador_id: UUID, *, bloquear: bool = False) -> Pedido:
        consulta = select(Pedido).where(Pedido.id == pedido_id, Pedido.comprador_id == comprador_id)
        if bloquear:
            # Serializa aberturas simultâneas e o registro do repasse pelo admin.
            consulta = consulta.with_for_update()
        pedido = self.db.scalar(consulta.execution_options(populate_existing=True))
        if pedido is None:
            # Pedido de outra pessoa também retorna 404, sem revelar que existe.
            raise self._recusar(status.HTTP_404_NOT_FOUND, "Pedido não encontrado.")
        return pedido

    def abrir(self, pedido_id: UUID, dados: ContestacaoCriacao) -> ContestacaoResposta:
        pedido = self._pedido_do_comprador(pedido_id, dados.comprador_id, bloquear=True)

        comprador_ativo = self.db.scalar(
            select(Usuario.id).where(
                Usuario.id == dados.comprador_id,
                Usuario.status == StatusUsuario.ATIVO,
                Usuario.deletado_em.is_(None),
            )
        )
        if comprador_ativo is None:
            raise self._recusar(status.HTTP_403_FORBIDDEN, "Sua conta precisa estar ativa para abrir uma contestação.")

        if pedido_id in pedidos_com_contestacao_ativa(self.db, [pedido_id]):
            raise self._recusar(status.HTTP_409_CONFLICT, MENSAGEM_ATIVA)

        if pedido.status == StatusPedido.REEMBOLSADO:
            raise self._recusar(status.HTTP_409_CONFLICT, "Este pedido já foi reembolsado.")
        if pedido.status != StatusPedido.PAGO:
            raise self._recusar(status.HTTP_409_CONFLICT, "Só é possível contestar pedidos pagos.")

        repasse = self.db.scalar(select(Repasse).where(Repasse.pedido_id == pedido_id))
        if repasse is not None and repasse.status == StatusRepasse.PAGO:
            raise self._recusar(
                status.HTTP_409_CONFLICT,
                "O valor desta compra já foi repassado ao vendedor. Fale com o suporte da Obra Circular.",
            )

        # Conferido depois dos bloqueios.
        if not dentro_do_prazo(pedido, self.settings, _agora()):
            raise self._recusar(
                status.HTTP_409_CONFLICT,
                f"O prazo para contestar terminou {self.settings.contestacao_prazo_dias} dias após a entrega.",
            )

        contestacao = Contestacao(
            pedido_id=pedido_id,
            comprador_id=dados.comprador_id,
            motivo=dados.motivo,
            descricao=dados.descricao,
        )
        self.db.add(contestacao)
        try:
            self.db.commit()
        except IntegrityError:
            # Outra abertura do mesmo pedido venceu a corrida (índice único parcial).
            raise self._recusar(status.HTTP_409_CONFLICT, MENSAGEM_ATIVA) from None
        self.db.refresh(contestacao)
        return self._resposta(contestacao)

    def listar(self, pedido_id: UUID, comprador_id: UUID) -> ContestacaoLista:
        self._pedido_do_comprador(pedido_id, comprador_id)
        contestacoes = self.db.scalars(
            select(Contestacao)
            .where(Contestacao.pedido_id == pedido_id)
            .order_by(Contestacao.criado_em.desc(), Contestacao.id.desc())
        ).all()
        return ContestacaoLista(items=[self._resposta(c) for c in contestacoes], total=len(contestacoes))

    @staticmethod
    def _resposta(contestacao: Contestacao) -> ContestacaoResposta:
        resposta = ContestacaoResposta.model_validate(contestacao)
        return resposta.model_copy(
            update={
                "criado_em": _com_fuso(resposta.criado_em),
                "atualizado_em": _com_fuso(resposta.atualizado_em),
                "resolvida_em": _com_fuso(resposta.resolvida_em) if resposta.resolvida_em else None,
            }
        )
