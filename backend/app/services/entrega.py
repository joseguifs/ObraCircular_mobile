"""Confirmação de entrega das vendas com o PIN gerado após o pagamento.

Quando o Pix é aprovado, o pedido recebe um PIN de 6 dígitos visível apenas
para o comprador. Na retirada ou entrega, o comprador informa o PIN e o
vendedor o digita no app; só assim a entrega é registrada. Para impedir
tentativas por força bruta, o pedido é bloqueado após erros consecutivos.
"""
from __future__ import annotations

import hmac
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.anuncio import Anuncio
from app.models.enums import StatusPedido
from app.models.pedido import Pedido
from app.models.usuario import Usuario
from app.schemas.pedido import ConfirmarEntrega, VendaResposta
from app.services.contestacoes import pedidos_com_contestacao_ativa

MAX_TENTATIVAS_PIN = 5
MENSAGEM_BLOQUEADO = (
    "Limite de tentativas atingido. Peça ao comprador para conferir o PIN em \"Meus pedidos\" "
    "e entre em contato com o suporte da Obra Circular."
)


def _com_fuso(valor: datetime) -> datetime:
    # O SQLite dos testes devolve datas sem fuso; o PostgreSQL devolve em UTC.
    return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)


def _erro(codigo: int, mensagem: str) -> HTTPException:
    return HTTPException(status_code=codigo, detail=mensagem)


class EntregaService:
    def __init__(self, db: Session):
        self.db = db

    def listar_vendas(self, vendedor_id: UUID) -> list[VendaResposta]:
        """Vendas pagas do vendedor, com as entregas pendentes primeiro."""
        linhas = self.db.execute(
            select(Pedido, Usuario.nome)
            .join(Anuncio, Anuncio.id == Pedido.anuncio_id)
            .join(Usuario, Usuario.id == Pedido.comprador_id)
            .where(Anuncio.vendedor_id == vendedor_id, Pedido.status == StatusPedido.PAGO)
            .order_by(Pedido.entregue_em.is_not(None), Pedido.pago_em.desc(), Pedido.id.desc())
            .execution_options(populate_existing=True)
        ).all()
        contestadas = pedidos_com_contestacao_ativa(self.db, [pedido.id for pedido, _ in linhas])
        return [self._resposta(pedido, nome, pedido.id in contestadas) for pedido, nome in linhas]

    def confirmar_entrega(self, pedido_id: UUID, dados: ConfirmarEntrega) -> VendaResposta:
        linha = self.db.execute(
            select(Pedido, Anuncio.vendedor_id)
            .join(Anuncio, Anuncio.id == Pedido.anuncio_id)
            .where(Pedido.id == pedido_id)
            .with_for_update(of=Pedido)
        ).first()
        if linha is None or linha.vendedor_id != dados.vendedor_id:
            self.db.rollback()
            raise _erro(status.HTTP_404_NOT_FOUND, "Venda não encontrada.")
        pedido: Pedido = linha.Pedido

        if pedido.status != StatusPedido.PAGO:
            self.db.rollback()
            raise _erro(status.HTTP_409_CONFLICT, "A entrega só pode ser confirmada em pedidos pagos.")
        if pedido.entregue_em is not None:
            self.db.rollback()
            raise _erro(status.HTTP_409_CONFLICT, "A entrega deste pedido já foi confirmada.")
        if not pedido.pin_entrega:
            self.db.rollback()
            raise _erro(status.HTTP_409_CONFLICT, "Este pedido ainda não possui PIN de entrega.")
        if pedido.tentativas_pin >= MAX_TENTATIVAS_PIN:
            self.db.rollback()
            raise _erro(status.HTTP_423_LOCKED, MENSAGEM_BLOQUEADO)

        if not hmac.compare_digest(pedido.pin_entrega.encode(), dados.pin.encode()):
            pedido.tentativas_pin += 1
            self.db.commit()
            restantes = MAX_TENTATIVAS_PIN - pedido.tentativas_pin
            if restantes <= 0:
                raise _erro(status.HTTP_423_LOCKED, MENSAGEM_BLOQUEADO)
            sufixo = "tentativa restante" if restantes == 1 else "tentativas restantes"
            raise _erro(status.HTTP_400_BAD_REQUEST, f"PIN incorreto. {restantes} {sufixo}.")

        pedido.entregue_em = datetime.now(timezone.utc)
        self.db.commit()
        nome = self.db.scalar(select(Usuario.nome).where(Usuario.id == pedido.comprador_id)) or ""
        return self._resposta(pedido, nome, bool(pedidos_com_contestacao_ativa(self.db, [pedido.id])))

    @staticmethod
    def _resposta(pedido: Pedido, comprador_nome: str, contestacao_ativa: bool = False) -> VendaResposta:
        return VendaResposta(
            id=pedido.id,
            anuncio_id=pedido.anuncio_id,
            comprador_id=pedido.comprador_id,
            comprador_nome=comprador_nome,
            titulo=pedido.titulo,
            quantidade=pedido.quantidade,
            unidade=pedido.unidade,
            valor_total=pedido.valor_total,
            status=pedido.status,
            pago_em=_com_fuso(pedido.pago_em) if pedido.pago_em else None,
            entregue_em=_com_fuso(pedido.entregue_em) if pedido.entregue_em else None,
            tentativas_restantes=max(MAX_TENTATIVAS_PIN - pedido.tentativas_pin, 0),
            contestacao_ativa=contestacao_ativa,
        )
