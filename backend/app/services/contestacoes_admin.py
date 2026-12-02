"""Análise das contestações pelo admin e fila de reembolsos aos compradores.

O admin aceita ou recusa cada contestação com uma justificativa, que o comprador
vê no histórico. A contestação aceita continua ativa, com o repasse ao vendedor
bloqueado, e entra na fila de reembolsos. O admin devolve o valor pelo painel do
Mercado Pago e registra aqui que o reembolso foi feito, o que conclui a contestação
(RESOLVIDA). Se o Mercado Pago avisar o reembolso antes (webhook ou sincronização),
a contestação é concluída automaticamente.
"""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, aliased

from app.models.anuncio import Anuncio
from app.models.contestacao import Contestacao
from app.models.enums import (
    STATUS_CONTESTACAO_AGUARDANDO_ANALISE,
    FiltroContestacaoAdmin,
    StatusContestacao,
    StatusPagamento,
    StatusPedido,
    StatusReembolso,
)
from app.models.pagamento import Pagamento
from app.models.pedido import Pedido
from app.models.usuario import Usuario
from app.schemas.admin import ContestacaoAdminDecisao, ContestacaoAdminResposta
from app.services.contestacoes import resolver_contestacao_reembolsada
from app.services.pagamento_pix import marcar_pedido_reembolsado
from app.services.repasses import pagamentos_confirmados


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _com_fuso(valor: datetime | None) -> datetime | None:
    # O SQLite dos testes devolve datas sem fuso; o PostgreSQL devolve em UTC.
    if valor is None:
        return None
    return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)


def _erro(codigo: int, mensagem: str) -> HTTPException:
    return HTTPException(status_code=codigo, detail=mensagem)


class ContestacaoAdminService:
    def __init__(self, db: Session):
        self.db = db

    def _consulta(self) -> Select:
        comprador = aliased(Usuario)
        vendedor = aliased(Usuario)
        pagamentos = pagamentos_confirmados()
        return (
            select(Contestacao, Pedido, comprador, vendedor, pagamentos.c.pagamento_externo_id)
            .join(Pedido, Pedido.id == Contestacao.pedido_id)
            .join(Anuncio, Anuncio.id == Pedido.anuncio_id)
            .join(comprador, comprador.id == Pedido.comprador_id)
            .join(vendedor, vendedor.id == Anuncio.vendedor_id)
            .outerjoin(pagamentos, pagamentos.c.pedido_id == Pedido.id)
        )

    @staticmethod
    def _montar(
        contestacao: Contestacao,
        pedido: Pedido,
        comprador: Usuario,
        vendedor: Usuario,
        pagamento_externo_id: str | None,
    ) -> ContestacaoAdminResposta:
        return ContestacaoAdminResposta(
            id=contestacao.id,
            pedido_id=pedido.id,
            anuncio_id=pedido.anuncio_id,
            titulo=pedido.titulo,
            valor_total=pedido.valor_total,
            pedido_status=pedido.status,
            pedido_pago_em=_com_fuso(pedido.pago_em),
            pedido_entregue_em=_com_fuso(pedido.entregue_em),
            comprador_id=comprador.id,
            comprador_nome=comprador.nome,
            comprador_email=comprador.email,
            comprador_telefone=comprador.telefone,
            vendedor_id=vendedor.id,
            vendedor_nome=vendedor.nome,
            motivo=contestacao.motivo,
            descricao=contestacao.descricao,
            status=contestacao.status,
            criado_em=_com_fuso(contestacao.criado_em),
            resolucao=contestacao.resolucao,
            resolvida_por=contestacao.resolvida_por,
            resolvida_em=_com_fuso(contestacao.resolvida_em),
            pagamento_externo_id=pagamento_externo_id,
            reembolsado_em=_com_fuso(contestacao.reembolsado_em),
            reembolsado_por=contestacao.reembolsado_por,
            reembolso_observacao=contestacao.reembolso_observacao,
        )

    def _listar(self, consulta: Select, limite: int) -> list[ContestacaoAdminResposta]:
        linhas = self.db.execute(consulta.limit(limite).execution_options(populate_existing=True)).all()
        return [self._montar(*linha) for linha in linhas]

    def obter(self, contestacao_id: UUID) -> ContestacaoAdminResposta:
        linha = self.db.execute(
            self._consulta().where(Contestacao.id == contestacao_id).execution_options(populate_existing=True)
        ).first()
        if linha is None:
            raise _erro(status.HTTP_404_NOT_FOUND, "Contestação não encontrada.")
        return self._montar(*linha)

    # ----------------------------------------------------------------- análise

    def listar(self, filtro: FiltroContestacaoAdmin | None, limite: int) -> list[ContestacaoAdminResposta]:
        consulta = self._consulta()
        if filtro == FiltroContestacaoAdmin.AGUARDANDO_ANALISE:
            # As mais antigas primeiro: quem espera há mais tempo é atendido antes.
            return self._listar(
                consulta.where(Contestacao.status.in_(STATUS_CONTESTACAO_AGUARDANDO_ANALISE)).order_by(
                    Contestacao.criado_em.asc(), Contestacao.id
                ),
                limite,
            )
        if filtro is not None:
            consulta = consulta.where(Contestacao.status == filtro.value)
        return self._listar(consulta.order_by(Contestacao.criado_em.desc(), Contestacao.id.desc()), limite)

    def _bloquear(self, contestacao_id: UUID) -> tuple[Contestacao, Pedido]:
        contestacao = self.db.scalar(
            select(Contestacao)
            .where(Contestacao.id == contestacao_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if contestacao is None:
            self.db.rollback()
            raise _erro(status.HTTP_404_NOT_FOUND, "Contestação não encontrada.")
        # Mesmo bloqueio usado na abertura e no repasse: as três operações se serializam.
        pedido = self.db.scalar(
            select(Pedido)
            .where(Pedido.id == contestacao.pedido_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return contestacao, pedido

    def decidir(self, contestacao_id: UUID, dados: ContestacaoAdminDecisao, admin_id: UUID) -> ContestacaoAdminResposta:
        contestacao, pedido = self._bloquear(contestacao_id)
        if contestacao.status not in STATUS_CONTESTACAO_AGUARDANDO_ANALISE:
            # Uma segunda decisão não substitui a primeira análise.
            self.db.rollback()
            raise _erro(status.HTTP_409_CONFLICT, "Esta contestação já foi analisada.")

        agora = _agora()
        contestacao.status = dados.status
        contestacao.resolucao = dados.resolucao
        contestacao.resolvida_por = admin_id
        contestacao.resolvida_em = agora
        if dados.status == StatusContestacao.ACEITA and pedido.status == StatusPedido.REEMBOLSADO:
            # O valor já voltou ao comprador (ex.: estorno feito antes da análise).
            resolver_contestacao_reembolsada(self.db, pedido.id, agora, admin_id=admin_id)
        self.db.commit()
        return self.obter(contestacao_id)

    # --------------------------------------------------------------- reembolsos

    def listar_reembolsos(self, situacao: StatusReembolso | None, limite: int) -> list[ContestacaoAdminResposta]:
        """Contestações aceitas a reembolsar e as já reembolsadas."""
        consulta = self._consulta()
        if situacao == StatusReembolso.PENDENTE:
            return self._listar(
                consulta.where(Contestacao.status == StatusContestacao.ACEITA).order_by(
                    Contestacao.resolvida_em.asc(), Contestacao.id
                ),
                limite,
            )
        if situacao == StatusReembolso.FEITO:
            consulta = consulta.where(Contestacao.status == StatusContestacao.RESOLVIDA)
        else:
            consulta = consulta.where(
                Contestacao.status.in_((StatusContestacao.ACEITA, StatusContestacao.RESOLVIDA))
            )
        return self._listar(
            consulta.order_by(Contestacao.resolvida_em.desc(), Contestacao.id.desc()), limite
        )

    def registrar_reembolso(
        self, contestacao_id: UUID, admin_id: UUID, observacao: str | None
    ) -> ContestacaoAdminResposta:
        """Registra que o admin já devolveu o valor ao comprador pelo Mercado Pago."""
        contestacao, pedido = self._bloquear(contestacao_id)
        if contestacao.status == StatusContestacao.RESOLVIDA:
            self.db.rollback()
            raise _erro(status.HTTP_409_CONFLICT, "O reembolso desta contestação já foi registrado.")
        if contestacao.status != StatusContestacao.ACEITA:
            self.db.rollback()
            raise _erro(status.HTTP_409_CONFLICT, "Somente contestações aceitas aguardam reembolso.")

        agora = _agora()
        if pedido.status == StatusPedido.REEMBOLSADO:
            # O pedido já constava como reembolsado: só conclui a contestação.
            resolver_contestacao_reembolsada(self.db, pedido.id, agora, admin_id=admin_id, observacao=observacao)
        else:
            for pagamento in self.db.scalars(
                select(Pagamento).where(
                    Pagamento.pedido_id == pedido.id, Pagamento.status == StatusPagamento.APROVADO
                )
            ):
                pagamento.status = StatusPagamento.REEMBOLSADO
            anuncio = self.db.get(Anuncio, pedido.anuncio_id)
            marcar_pedido_reembolsado(self.db, pedido, anuncio, agora, admin_id=admin_id, observacao=observacao)
        self.db.commit()
        return self.obter(contestacao_id)

    def resumo(self) -> dict[str, int]:
        aguardando = self.db.scalar(
            select(func.count())
            .select_from(Contestacao)
            .where(Contestacao.status.in_(STATUS_CONTESTACAO_AGUARDANDO_ANALISE))
        )
        reembolsos = self.db.scalar(
            select(func.count()).select_from(Contestacao).where(Contestacao.status == StatusContestacao.ACEITA)
        )
        return {"aguardando_analise": aguardando or 0, "reembolsos_pendentes": reembolsos or 0}
