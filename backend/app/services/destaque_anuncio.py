"""Destaque pago de anúncios, seguindo as regras da versão web.

O vendedor paga um valor fixo para que um anúncio próprio apareça antes dos
demais por alguns dias. Na versão web o pagamento é feito pelo Checkout Pro; no
mobile ele usa o mesmo Pix com QR code dos pedidos, recebido pela Obra Circular.
A confirmação vem do webhook (ou da sincronização sob demanda), sempre
consultando o pagamento na API do Mercado Pago.

Regras (docs/domain/destaque_anuncio.md da web):
- só o vendedor destaca, e apenas anúncios ATIVO e não excluídos;
- no máximo uma compra aguardando pagamento por anúncio; um Pix ainda válido é reaproveitado;
- o `external_reference` é `destaque:<id>`;
- a aprovação grava o fim do período em `anuncios.destaque_ate`; se o anúncio já
  estiver em destaque, o novo período começa ao fim do atual;
- pagamento aprovado é sempre honrado, mesmo com o QR code vencido;
- estorno retira de `destaque_ate` apenas o tempo ainda não usufruído da compra;
- reaplicar o mesmo estado não estende o destaque de novo.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.integrations.mercado_pago import MercadoPagoErro, MercadoPagoGateway
from app.models.anuncio import Anuncio
from app.models.destaque_anuncio import REFERENCIA_DESTAQUE, DestaqueAnuncio
from app.models.enums import MetodoPagamento, StatusAnuncio, StatusDestaque, StatusPagamento, StatusUsuario
from app.models.usuario import Usuario
from app.schemas.destaque import DestaqueCheckoutCreate, DestaquePreco, DestaqueResposta
from app.schemas.pedido import CobrancaPix
from app.services.pagamento_pix import (
    CENTAVOS,
    MINUTOS_MINIMOS_PIX,
    STATUS_FINAIS_PAGAMENTO,
    STATUS_INUTILIZAVEIS,
    PagamentoPixService,
    _agora,
    _com_fuso,
    _data_mp,
)

logger = logging.getLogger(__name__)


def eh_referencia_destaque(external_reference: object) -> bool:
    return str(external_reference or "").startswith(REFERENCIA_DESTAQUE)


# Prefixo do id externo das compras com pagamento simulado (nunca enviadas ao Mercado Pago).
PREFIXO_SIMULADO = "simulado-"


def eh_compra_simulada(destaque: DestaqueAnuncio) -> bool:
    return str(destaque.pagamento_externo_id or "").startswith(PREFIXO_SIMULADO)


def _qr_code_base64(conteudo: str) -> str | None:
    """Imagem PNG do QR code em base64, se a biblioteca `qrcode` estiver instalada."""
    try:
        import qrcode
    except ImportError:
        return None
    import base64
    from io import BytesIO

    saida = BytesIO()
    qrcode.make(conteudo, border=2).save(saida, format="PNG")
    return base64.b64encode(saida.getvalue()).decode("ascii")


def _erro(codigo: int, mensagem: str) -> HTTPException:
    return HTTPException(status_code=codigo, detail=mensagem)


class DestaqueAnuncioService:
    def __init__(
        self,
        db: Session,
        *,
        settings: Settings | None = None,
        gateway: MercadoPagoGateway | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self._gateway = gateway

    # ------------------------------------------------------------------ preço

    def preco(self) -> DestaquePreco:
        return DestaquePreco(
            valor=self.settings.featured_ad_price.quantize(CENTAVOS),
            duracao_dias=self.settings.featured_ad_duration_days,
            simulado=self.settings.featured_ad_simulated_payment,
        )

    # --------------------------------------------------------------- checkout

    def criar_checkout(self, dados: DestaqueCheckoutCreate) -> DestaqueResposta:
        simulado = self.settings.featured_ad_simulated_payment
        gateway = None if simulado else self.gateway
        agora = _agora()

        vendedor = self.db.scalar(
            select(Usuario).where(
                Usuario.id == dados.vendedor_id,
                Usuario.status == StatusUsuario.ATIVO,
                Usuario.deletado_em.is_(None),
            )
        )
        if vendedor is None:
            raise _erro(status.HTTP_403_FORBIDDEN, "Sua conta precisa estar ativa para destacar anúncios.")

        anuncio = self.db.scalar(select(Anuncio).where(Anuncio.id == dados.anuncio_id).with_for_update())
        if anuncio is None or anuncio.deletado_em is not None:
            self.db.rollback()
            raise _erro(status.HTTP_404_NOT_FOUND, "Anúncio não encontrado.")
        if anuncio.vendedor_id != vendedor.id:
            self.db.rollback()
            raise _erro(status.HTTP_403_FORBIDDEN, "Somente o vendedor pode destacar este anúncio.")
        if anuncio.status != StatusAnuncio.ATIVO:
            self.db.rollback()
            raise _erro(status.HTTP_409_CONFLICT, "Apenas anúncios disponíveis podem ser destacados.")

        pendente = self.db.scalar(
            select(DestaqueAnuncio)
            .where(
                DestaqueAnuncio.anuncio_id == anuncio.id,
                DestaqueAnuncio.status == StatusDestaque.AGUARDANDO_PAGAMENTO,
            )
            .with_for_update()
        )
        if pendente is not None:
            if (
                pendente.qr_code
                and pendente.status_pagamento not in STATUS_INUTILIZAVEIS
                and _com_fuso(pendente.pagamento_expira_em) > agora
                # Não mistura uma compra simulada com uma real depois de trocar a configuração.
                and eh_compra_simulada(pendente) == simulado
            ):
                # Reaproveita o Pix ainda válido (ex.: o vendedor saiu da tela).
                self.db.commit()
                return self._resposta(pendente, anuncio)
            # O Pix anterior não pode mais ser pago: encerra a compra para gerar outra.
            self._cancelar(pendente, agora)
            self.db.flush()

        minutos = max(self.settings.mp_checkout_minutes, MINUTOS_MINIMOS_PIX)
        destaque = DestaqueAnuncio(
            anuncio_id=anuncio.id,
            vendedor_id=vendedor.id,
            valor=self.settings.featured_ad_price.quantize(CENTAVOS),
            duracao_dias=self.settings.featured_ad_duration_days,
            status=StatusDestaque.AGUARDANDO_PAGAMENTO,
            status_pagamento=StatusPagamento.CRIADO,
            pagamento_expira_em=(agora + timedelta(minutes=minutos)).replace(microsecond=0),
        )
        self.db.add(destaque)
        try:
            self.db.flush()
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise _erro(
                status.HTTP_409_CONFLICT,
                "Já existe um pagamento de destaque em andamento para este anúncio. Tente novamente.",
            ) from exc

        if simulado:
            return self._gerar_pix_simulado(destaque, anuncio)

        payload = self._payload_pix(destaque=destaque, anuncio=anuncio, vendedor=vendedor)
        try:
            resposta = gateway.criar_pagamento(payload, idempotency_key=f"destaque-{destaque.id}")
            transacao = (resposta.get("point_of_interaction") or {}).get("transaction_data") or {}
            qr_code = transacao.get("qr_code")
            if resposta.get("id") is None or not isinstance(qr_code, str) or not qr_code:
                raise KeyError(f"qr_code ausente (status={resposta.get('status')})")
        except (MercadoPagoErro, KeyError, AttributeError) as exc:
            PagamentoPixService._registrar_falha(exc)
            self._cancelar(destaque, _agora())
            self.db.commit()
            if isinstance(exc, MercadoPagoErro) and exc.status_code == 401:
                raise _erro(
                    status.HTTP_503_SERVICE_UNAVAILABLE,
                    "A credencial do Mercado Pago da Obra Circular foi recusada.",
                ) from exc
            raise _erro(
                status.HTTP_502_BAD_GATEWAY,
                "Não foi possível gerar o Pix do destaque no Mercado Pago.",
            ) from exc

        destaque.pagamento_externo_id = str(resposta["id"])
        destaque.qr_code = qr_code
        destaque.qr_code_base64 = transacao.get("qr_code_base64") or None
        destaque.ticket_url = transacao.get("ticket_url") or None
        destaque.metodo = MetodoPagamento.PIX
        destaque.status_pagamento = StatusPagamento.PENDENTE
        detalhe = resposta.get("status_detail")
        destaque.status_detalhe = str(detalhe)[:100] if detalhe is not None else None
        self.db.commit()
        return self._resposta(destaque, anuncio)

    def _gerar_pix_simulado(self, destaque: DestaqueAnuncio, anuncio: Anuncio) -> DestaqueResposta:
        """Pix de demonstração: não é enviado ao Mercado Pago e nenhum banco consegue pagá-lo."""
        codigo = f"OBRA CIRCULAR - PIX SIMULADO (DEMONSTRACAO) - DESTAQUE {destaque.id}"
        destaque.pagamento_externo_id = f"{PREFIXO_SIMULADO}{destaque.id}"
        destaque.qr_code = codigo
        destaque.qr_code_base64 = _qr_code_base64(codigo)
        destaque.metodo = MetodoPagamento.PIX
        destaque.status_pagamento = StatusPagamento.PENDENTE
        destaque.status_detalhe = "simulado"
        self.db.commit()
        return self._resposta(destaque, anuncio)

    def simular_pagamento(self, destaque_id: UUID, vendedor_id: UUID) -> DestaqueResposta:
        """Confirma o Pix de demonstração e ativa o destaque, sem cobrança real."""
        if not self.settings.featured_ad_simulated_payment:
            raise _erro(status.HTTP_409_CONFLICT, "O pagamento simulado está desligado neste servidor.")
        destaque = self.db.scalar(
            select(DestaqueAnuncio)
            .where(DestaqueAnuncio.id == destaque_id, DestaqueAnuncio.vendedor_id == vendedor_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if destaque is None:
            raise _erro(status.HTTP_404_NOT_FOUND, "Compra de destaque não encontrada.")
        if not eh_compra_simulada(destaque):
            self.db.rollback()
            raise _erro(status.HTTP_409_CONFLICT, "Esta compra usa o Pix real e não pode ser simulada.")
        agora = _agora()
        if destaque.status == StatusDestaque.AGUARDANDO_PAGAMENTO:
            if _com_fuso(destaque.pagamento_expira_em) <= agora:
                self._cancelar(destaque, agora)
                self.db.commit()
                raise _erro(status.HTTP_409_CONFLICT, "Este Pix expirou. Gere um novo para destacar o anúncio.")
            self._ativar(destaque, agora)
            destaque.status_detalhe = "simulado"
            self.db.commit()
        elif destaque.status != StatusDestaque.ATIVO:
            self.db.rollback()
            raise _erro(status.HTTP_409_CONFLICT, "Esta compra foi encerrada. Gere um novo Pix.")
        else:
            self.db.rollback()
        return self._resposta(destaque)

    def _payload_pix(self, *, destaque: DestaqueAnuncio, anuncio: Anuncio, vendedor: Usuario) -> dict[str, Any]:
        partes_nome = vendedor.nome.strip().split(maxsplit=1)
        email = vendedor.email
        if not self.settings.mp_live_mode and self.settings.mp_test_payer_email:
            email = self.settings.mp_test_payer_email
        payer: dict[str, Any] = {"email": email}
        if partes_nome:
            payer["first_name"] = partes_nome[0]
        if len(partes_nome) > 1:
            payer["last_name"] = partes_nome[1]

        payload: dict[str, Any] = {
            "transaction_amount": float(destaque.valor),
            "description": f"Obra Circular - destaque por {destaque.duracao_dias} dias"[:250],
            "payment_method_id": "pix",
            "external_reference": f"{REFERENCIA_DESTAQUE}{destaque.id}",
            "date_of_expiration": _data_mp(_com_fuso(destaque.pagamento_expira_em)),
            "payer": payer,
            "statement_descriptor": "OBRACIRCULAR",
            "metadata": {
                "tipo": "DESTAQUE_ANUNCIO",
                "destaque_id": str(destaque.id),
                "anuncio_id": str(anuncio.id),
            },
            "additional_info": {
                "items": [
                    {
                        "id": f"destaque-{anuncio.id}",
                        "title": f"Destaque de anúncio por {destaque.duracao_dias} dias",
                        "description": f"Destaque do anúncio: {anuncio.titulo}"[:256],
                        "category_id": "services",
                        "quantity": 1,
                        "unit_price": float(destaque.valor),
                    }
                ]
            },
        }
        url_notificacao = PagamentoPixService(self.db, settings=self.settings)._url_notificacao()
        if url_notificacao:
            payload["notification_url"] = url_notificacao
        return payload

    # --------------------------------------------------------------- consultas

    def obter(self, destaque_id: UUID, vendedor_id: UUID) -> DestaqueResposta:
        destaque = self._destaque_do_vendedor(destaque_id, vendedor_id)
        self._expirar_se_vencido(destaque)
        return self._resposta(destaque)

    def listar(self, vendedor_id: UUID, anuncio_id: UUID | None = None) -> list[DestaqueResposta]:
        """Compras de destaque do vendedor, da mais recente para a mais antiga."""
        consulta = select(DestaqueAnuncio).where(DestaqueAnuncio.vendedor_id == vendedor_id)
        if anuncio_id is not None:
            consulta = consulta.where(DestaqueAnuncio.anuncio_id == anuncio_id)
        destaques = self.db.scalars(
            consulta.order_by(DestaqueAnuncio.criado_em.desc(), DestaqueAnuncio.id.desc()).execution_options(
                populate_existing=True
            )
        ).all()
        for destaque in destaques:
            self._expirar_se_vencido(destaque)
        return [self._resposta(destaque) for destaque in destaques]

    def sincronizar(self, destaque_id: UUID, vendedor_id: UUID) -> DestaqueResposta:
        """Consulta o Mercado Pago pela compra, útil quando o webhook ainda não chegou."""
        destaque = self._destaque_do_vendedor(destaque_id, vendedor_id)
        # A compra simulada não existe no Mercado Pago: não há o que consultar.
        if not eh_compra_simulada(destaque) and destaque.status in (
            StatusDestaque.AGUARDANDO_PAGAMENTO,
            StatusDestaque.CANCELADO,
        ):
            try:
                pagamentos_mp = self.gateway.buscar_pagamentos(f"{REFERENCIA_DESTAQUE}{destaque.id}")
            except MercadoPagoErro as exc:
                logger.warning("Falha ao sincronizar destaque %s com o Mercado Pago: %s", destaque.id, exc)
                pagamentos_mp = []
            # Do mais antigo para o mais recente, para que o último estado prevaleça.
            for dados in reversed(pagamentos_mp):
                self.aplicar_pagamento(dados)
            destaque = self._destaque_do_vendedor(destaque_id, vendedor_id)
        self._expirar_se_vencido(destaque)
        return self._resposta(destaque)

    # ----------------------------------------------------------- conciliação

    def aplicar_pagamento(self, dados: dict[str, Any]) -> None:
        """Concilia um pagamento de destaque já consultado no Mercado Pago (idempotente)."""
        referencia = str(dados.get("external_reference") or "")
        try:
            destaque_id = UUID(referencia.removeprefix(REFERENCIA_DESTAQUE))
        except ValueError:
            logger.warning("Referência de destaque inválida no pagamento %s: ignorado.", dados.get("id"))
            return
        externo_id = str(dados.get("id")) if dados.get("id") is not None else None
        if externo_id is None:
            return

        destaque = self.db.scalar(
            select(DestaqueAnuncio)
            .where(DestaqueAnuncio.id == destaque_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if destaque is None:
            logger.warning("Destaque %s do pagamento %s não encontrado.", destaque_id, externo_id)
            self.db.rollback()
            return
        if destaque.pagamento_externo_id not in (None, externo_id):
            # Outro pagamento para a mesma compra: não estende o destaque duas vezes.
            logger.warning(
                "Pagamento %s não corresponde ao Pix %s do destaque %s: ignorado.",
                externo_id, destaque.pagamento_externo_id, destaque.id,
            )
            self.db.rollback()
            return

        valor = Decimal(str(dados.get("transaction_amount") or "0")).quantize(CENTAVOS)
        if valor != destaque.valor:
            logger.error(
                "Valor do pagamento %s (%s) difere do destaque %s (%s): ignorado.",
                externo_id, valor, destaque.id, destaque.valor,
            )
            self.db.rollback()
            return
        if self.settings.mp_live_mode and not dados.get("live_mode"):
            logger.error("Pagamento %s de teste recebido em modo produtivo: ignorado.", externo_id)
            self.db.rollback()
            return

        agora = _agora()
        status_mp = str(dados.get("status") or "")
        detalhe = dados.get("status_detail")
        final = destaque.status_pagamento in STATUS_FINAIS_PAGAMENTO

        destaque.pagamento_externo_id = externo_id
        destaque.metodo = PagamentoPixService._mapear_metodo(dados)
        destaque.status_detalhe = str(detalhe)[:100] if detalhe is not None else None

        if status_mp == "approved":
            if not final:
                self._ativar(destaque, agora)
        elif status_mp in {"pending", "authorized", "in_process"} and not final:
            destaque.status_pagamento = (
                StatusPagamento.EM_PROCESSAMENTO if status_mp == "in_process" else StatusPagamento.PENDENTE
            )
        elif status_mp == "rejected" and not final:
            destaque.status_pagamento = StatusPagamento.RECUSADO
        elif status_mp == "cancelled" and not final:
            self._cancelar(destaque, agora)
        elif status_mp in {"refunded", "charged_back"}:
            if destaque.status_pagamento != StatusPagamento.REEMBOLSADO:
                self._revogar(destaque, agora)
        self.db.commit()

    def _ativar(self, destaque: DestaqueAnuncio, agora: datetime) -> None:
        anuncio = self.db.scalar(select(Anuncio).where(Anuncio.id == destaque.anuncio_id).with_for_update())
        if anuncio is None:
            logger.error("Anúncio do destaque %s não encontrado.", destaque.id)
            return
        # Um destaque vigente é estendido em vez de sobreposto.
        atual = _com_fuso(anuncio.destaque_ate) if anuncio.destaque_ate else None
        inicio = max(agora, atual) if atual else agora
        fim = inicio + timedelta(days=destaque.duracao_dias)
        destaque.status = StatusDestaque.ATIVO
        destaque.status_pagamento = StatusPagamento.APROVADO
        destaque.aprovado_em = agora
        destaque.inicia_em = inicio
        destaque.expira_em = fim
        destaque.cancelado_em = None
        anuncio.destaque_ate = fim

    def _revogar(self, destaque: DestaqueAnuncio, agora: datetime) -> None:
        estava_ativo = destaque.status == StatusDestaque.ATIVO
        destaque.status_pagamento = StatusPagamento.REEMBOLSADO
        destaque.status = StatusDestaque.REEMBOLSADO
        destaque.cancelado_em = destaque.cancelado_em or agora
        if not estava_ativo or destaque.inicia_em is None or destaque.expira_em is None:
            return
        inicio, fim = _com_fuso(destaque.inicia_em), _com_fuso(destaque.expira_em)
        anuncio = self.db.scalar(select(Anuncio).where(Anuncio.id == destaque.anuncio_id).with_for_update())
        if anuncio is None or anuncio.destaque_ate is None:
            return
        atual = _com_fuso(anuncio.destaque_ate)
        # Remove apenas o tempo ainda não usufruído desta compra.
        restante = fim - max(inicio, agora)
        if restante > timedelta(0):
            novo_fim = atual - restante
            anuncio.destaque_ate = novo_fim if novo_fim > agora else None

    @staticmethod
    def _cancelar(destaque: DestaqueAnuncio, agora: datetime) -> None:
        if destaque.status == StatusDestaque.AGUARDANDO_PAGAMENTO:
            destaque.status = StatusDestaque.CANCELADO
            destaque.cancelado_em = agora
        if destaque.status_pagamento not in STATUS_FINAIS_PAGAMENTO:
            destaque.status_pagamento = StatusPagamento.CANCELADO

    # ----------------------------------------------------------- auxiliares

    @property
    def gateway(self) -> MercadoPagoGateway:
        if self._gateway is None:
            if self.settings.mp_access_token is None:
                raise _erro(
                    status.HTTP_503_SERVICE_UNAVAILABLE,
                    "O pagamento com Pix ainda não foi configurado (MP_ACCESS_TOKEN).",
                )
            self._gateway = MercadoPagoGateway(
                self.settings.mp_access_token.get_secret_value(), api_url=self.settings.mercado_pago_api_url
            )
        return self._gateway

    def _destaque_do_vendedor(self, destaque_id: UUID, vendedor_id: UUID) -> DestaqueAnuncio:
        destaque = self.db.scalar(
            select(DestaqueAnuncio)
            .where(DestaqueAnuncio.id == destaque_id, DestaqueAnuncio.vendedor_id == vendedor_id)
            .execution_options(populate_existing=True)
        )
        if destaque is None:
            raise _erro(status.HTTP_404_NOT_FOUND, "Compra de destaque não encontrada.")
        return destaque

    def _expirar_se_vencido(self, destaque: DestaqueAnuncio) -> None:
        agora = _agora()
        if (
            destaque.status == StatusDestaque.AGUARDANDO_PAGAMENTO
            and _com_fuso(destaque.pagamento_expira_em) <= agora
        ):
            self._cancelar(destaque, agora)
            self.db.commit()

    def _resposta(self, destaque: DestaqueAnuncio, anuncio: Anuncio | None = None) -> DestaqueResposta:
        anuncio = anuncio or self.db.get(Anuncio, destaque.anuncio_id)
        pix = None
        if destaque.status == StatusDestaque.AGUARDANDO_PAGAMENTO and destaque.qr_code:
            pix = CobrancaPix(
                qr_code=destaque.qr_code,
                qr_code_base64=destaque.qr_code_base64,
                ticket_url=destaque.ticket_url,
                expira_em=_com_fuso(destaque.pagamento_expira_em),
            )
        return DestaqueResposta(
            id=destaque.id,
            anuncio_id=destaque.anuncio_id,
            vendedor_id=destaque.vendedor_id,
            titulo_anuncio=anuncio.titulo if anuncio else "",
            valor=destaque.valor,
            duracao_dias=destaque.duracao_dias,
            status=destaque.status,
            status_pagamento=destaque.status_pagamento,
            metodo=destaque.metodo,
            criado_em=_com_fuso(destaque.criado_em),
            pagamento_expira_em=_com_fuso(destaque.pagamento_expira_em),
            aprovado_em=_com_fuso(destaque.aprovado_em) if destaque.aprovado_em else None,
            inicia_em=_com_fuso(destaque.inicia_em) if destaque.inicia_em else None,
            expira_em=_com_fuso(destaque.expira_em) if destaque.expira_em else None,
            cancelado_em=_com_fuso(destaque.cancelado_em) if destaque.cancelado_em else None,
            anuncio_destaque_ate=_com_fuso(anuncio.destaque_ate) if anuncio and anuncio.destaque_ate else None,
            pix=pix,
            simulado=eh_compra_simulada(destaque),
        )
