import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.session import get_db
from app.models.anuncio import Anuncio
from app.models.contestacao import Contestacao
from app.models.pagamento import Pagamento
from app.models.pedido import Pedido
from app.models.repasse import Repasse
from app.models.usuario import Usuario
from app.routes import contestacoes, pagamentos

DADOS = {"motivo": "PRODUTO_DANIFICADO", "descricao": "Parte das telhas chegou quebrada."}


class ContestacoesTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

        @event.listens_for(self.engine, "connect")
        def registrar_funcoes(conexao, _):
            conexao.create_function("gen_random_uuid", 0, lambda: uuid4().hex)

        for modelo in (Usuario, Anuncio, Pedido, Pagamento, Repasse, Contestacao):
            modelo.__table__.create(self.engine)
        self.db = Session(self.engine, expire_on_commit=False)

        self.vendedor_id, self.comprador_id, self.outro_id = uuid4(), uuid4(), uuid4()
        self.db.add_all([
            Usuario(id=self.vendedor_id, nome="Maria Silva", email="maria@example.com", senha_hash="h",
                    status="ATIVO", chave_pix_tipo="EMAIL", chave_pix="maria@example.com"),
            Usuario(id=self.comprador_id, nome="João Souza", email="joao@example.com", senha_hash="h",
                    status="ATIVO"),
            Usuario(id=self.outro_id, nome="Ana Lima", email="ana@example.com", senha_hash="h", status="ATIVO"),
        ])
        self.db.commit()
        self.agora = datetime.now(timezone.utc).replace(microsecond=0)

        settings = Settings(_env_file=None, database_url="sqlite://", contestacao_prazo_dias=7)
        self.patches = [
            patch("app.services.contestacoes.get_settings", return_value=settings),
            patch("app.services.pagamento_pix.get_settings", return_value=settings),
        ]
        for item in self.patches:
            item.start()

        app = FastAPI()
        app.include_router(pagamentos.pedidos_router, prefix="/api/v1/pedidos")
        app.include_router(contestacoes.router, prefix="/api/v1/pedidos")
        app.dependency_overrides[get_db] = lambda: self.db
        self.client = TestClient(app)

    def tearDown(self):
        for item in self.patches:
            item.stop()
        self.client.close()
        self.db.close()
        self.engine.dispose()

    def criar_pedido(self, status="PAGO", pago_ha=timedelta(days=2), entregue_ha=timedelta(days=1),
                     comprador_id=None):
        """Pedido pago; entregue_ha=None cria um pedido ainda não entregue."""
        anuncio_id, pedido_id = uuid4(), uuid4()
        pago_em = self.agora - pago_ha
        self.db.add(Anuncio(
            id=anuncio_id, titulo="Telhas cerâmicas", descricao="Lote com 200 telhas.",
            categoria_id=uuid4(), vendedor_id=self.vendedor_id, endereco_id=uuid4(),
            preco=Decimal("300.00"), quantidade=Decimal("0"), unidade="UNIDADE", status="ESGOTADO",
        ))
        self.db.flush()
        self.db.add(Pedido(
            id=pedido_id, comprador_id=comprador_id or self.comprador_id, anuncio_id=anuncio_id,
            titulo="Telhas cerâmicas", quantidade=Decimal("200"), unidade="UNIDADE",
            valor_total=Decimal("300.00"), status=status, criado_em=pago_em, atualizado_em=pago_em,
            expira_em=pago_em + timedelta(minutes=30),
            pago_em=pago_em if status in ("PAGO", "REEMBOLSADO") else None,
            entregue_em=self.agora - entregue_ha if entregue_ha and status in ("PAGO", "REEMBOLSADO") else None,
        ))
        self.db.commit()
        return pedido_id

    def url(self, pedido_id):
        return f"/api/v1/pedidos/{pedido_id}/contestacoes"

    def abrir(self, pedido_id, comprador_id=None, **dados):
        corpo = {"comprador_id": str(comprador_id or self.comprador_id), **DADOS, **dados}
        return self.client.post(self.url(pedido_id), json=corpo)

    def listar(self, pedido_id, comprador_id=None):
        return self.client.get(self.url(pedido_id), params={"comprador_id": str(comprador_id or self.comprador_id)})

    def pedido(self, pedido_id):
        resposta = self.client.get(f"/api/v1/pedidos/{pedido_id}", params={"comprador_id": str(self.comprador_id)})
        self.assertEqual(resposta.status_code, 200, resposta.text)
        return resposta.json()

    def test_abre_contestacao_e_consulta_historico(self):
        pedido_id = self.criar_pedido()
        antes = self.pedido(pedido_id)
        self.assertTrue(antes["pode_contestar"])
        self.assertFalse(antes["contestacao_ativa"])
        prazo = datetime.fromisoformat(antes["prazo_contestacao_em"])
        # Sete dias contados da entrega, não do pagamento.
        self.assertEqual(prazo, self.agora - timedelta(days=1) + timedelta(days=7))

        resposta = self.abrir(pedido_id, descricao="  Parte das telhas chegou quebrada.  ")
        self.assertEqual(resposta.status_code, 201, resposta.text)
        corpo = resposta.json()
        self.assertEqual(corpo["status"], "ABERTA")
        self.assertEqual(corpo["motivo"], "PRODUTO_DANIFICADO")
        self.assertEqual(corpo["descricao"], "Parte das telhas chegou quebrada.")
        self.assertEqual(corpo["pedido_id"], str(pedido_id))
        self.assertIsNone(corpo["resolucao"])

        historico = self.listar(pedido_id).json()
        self.assertEqual(historico["total"], 1)
        self.assertEqual(historico["items"][0]["id"], corpo["id"])

        depois = self.pedido(pedido_id)
        self.assertTrue(depois["contestacao_ativa"])
        self.assertFalse(depois["pode_contestar"])
        # A lista de "Meus pedidos" usa a mesma situação.
        lista = self.client.get("/api/v1/pedidos", params={"comprador_id": str(self.comprador_id)}).json()
        self.assertTrue(lista[0]["contestacao_ativa"])

    def test_permite_uma_contestacao_ativa_por_pedido(self):
        pedido_id = self.criar_pedido()
        self.assertEqual(self.abrir(pedido_id).status_code, 201)
        repetida = self.abrir(pedido_id, motivo="OUTRO")
        self.assertEqual(repetida.status_code, 409)
        self.assertIn("em andamento", repetida.json()["detail"])
        self.assertEqual(self.listar(pedido_id).json()["total"], 1)

        # Depois de encerrada, o comprador pode contestar de novo dentro do prazo.
        contestacao = self.db.query(Contestacao).one()
        contestacao.status = "RECUSADA"
        contestacao.resolucao = "Fotos não mostram o problema."
        self.db.commit()
        self.assertEqual(self.abrir(pedido_id).status_code, 201)
        self.assertEqual(self.listar(pedido_id).json()["total"], 2)

    def test_somente_o_comprador_acessa_o_pedido(self):
        pedido_id = self.criar_pedido()
        self.assertEqual(self.abrir(pedido_id, comprador_id=self.outro_id).status_code, 404)
        self.assertEqual(self.listar(pedido_id, comprador_id=self.outro_id).status_code, 404)
        self.assertEqual(self.abrir(uuid4()).status_code, 404)
        self.assertEqual(self.listar(uuid4()).status_code, 404)
        self.assertEqual(self.db.query(Contestacao).count(), 0)

    def test_exige_comprador_ativo(self):
        pedido_id = self.criar_pedido()
        self.db.get(Usuario, self.comprador_id).status = "BLOQUEADO"
        self.db.commit()
        self.assertEqual(self.abrir(pedido_id).status_code, 403)

    def test_recusa_pedidos_que_nao_estao_pagos(self):
        for status in ("AGUARDANDO_PAGAMENTO", "CANCELADO", "EXPIRADO", "REEMBOLSADO"):
            with self.subTest(status=status):
                pedido_id = self.criar_pedido(status=status)
                self.assertFalse(self.pedido(pedido_id)["pode_contestar"])
                self.assertEqual(self.abrir(pedido_id).status_code, 409)
        self.assertEqual(self.db.query(Contestacao).count(), 0)

    def test_pedido_nao_entregue_pode_ser_contestado_sem_prazo(self):
        # Ex.: "não recebi o pedido" semanas depois do pagamento, antes do repasse.
        pedido_id = self.criar_pedido(pago_ha=timedelta(days=30), entregue_ha=None)
        corpo = self.pedido(pedido_id)
        self.assertIsNone(corpo["prazo_contestacao_em"])
        self.assertTrue(corpo["pode_contestar"])
        self.assertEqual(self.abrir(pedido_id, motivo="PEDIDO_NAO_RECEBIDO").status_code, 201)

    def test_prazo_inclui_o_ultimo_instante(self):
        no_limite = self.criar_pedido(pago_ha=timedelta(days=8), entregue_ha=timedelta(days=7))
        vencido = self.criar_pedido(pago_ha=timedelta(days=8), entregue_ha=timedelta(days=7))
        with patch("app.services.contestacoes._agora", return_value=self.agora):
            self.assertEqual(self.abrir(no_limite).status_code, 201)
        with patch("app.services.contestacoes._agora", return_value=self.agora + timedelta(seconds=1)):
            self.assertFalse(self.pedido(vencido)["pode_contestar"])
            resposta = self.abrir(vencido)
        self.assertEqual(resposta.status_code, 409)
        self.assertIn("prazo", resposta.json()["detail"])

    def test_recusa_pedido_ja_repassado_ao_vendedor(self):
        pedido_id = self.criar_pedido()
        self.db.add(Repasse(
            id=uuid4(), pedido_id=pedido_id, vendedor_id=self.vendedor_id, valor_bruto=Decimal("300.00"),
            taxa_marketplace=Decimal("60.00"), valor_liquido=Decimal("240.00"), status="PAGO", pago_em=self.agora,
        ))
        self.db.commit()
        self.assertFalse(self.pedido(pedido_id)["pode_contestar"])
        resposta = self.abrir(pedido_id)
        self.assertEqual(resposta.status_code, 409)
        self.assertIn("repassado", resposta.json()["detail"])

    def test_valida_motivo_descricao_e_campos_extras(self):
        pedido_id = self.criar_pedido()
        for dados in (
            {"motivo": "ARREPENDIMENTO"},
            {"descricao": ""},
            {"descricao": "   "},
            {"descricao": "a" * 5001},
            {"status": "ACEITA"},
        ):
            with self.subTest(dados=dados):
                self.assertEqual(self.abrir(pedido_id, **dados).status_code, 422)
        self.assertEqual(self.abrir(pedido_id, descricao="a" * 5000).status_code, 201)


if __name__ == "__main__":
    unittest.main()
