import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.session import get_db
from app.models.anuncio import Anuncio
from app.models.categoria import Categoria
from app.models.contestacao import Contestacao
from app.models.destaque_anuncio import DestaqueAnuncio
from app.models.endereco import Endereco
from app.models.pagamento import Pagamento
from app.models.pedido import Pedido
from app.models.repasse import Repasse
from app.models.usuario import Usuario
from app.routes import anuncios, destaques, pagamentos
from test_pagamentos import SEGREDO, GatewayFalso, assinar


def _com_fuso(valor):
    return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)


class DestaqueAnuncioTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

        @event.listens_for(self.engine, "connect")
        def registrar_funcoes(conexao, _):
            conexao.create_function("gen_random_uuid", 0, lambda: uuid4().hex)

        for modelo in (Usuario, Categoria):
            modelo.__table__.create(self.engine)
        # As CHECKs de endereço usam regex do PostgreSQL (~), que o SQLite não entende.
        with self.engine.begin() as conexao:
            conexao.exec_driver_sql(
                """
                CREATE TABLE enderecos (
                    id UUID PRIMARY KEY,
                    usuario_id UUID NOT NULL REFERENCES usuarios (id),
                    cep VARCHAR(8) NOT NULL,
                    logradouro VARCHAR(150) NOT NULL,
                    numero VARCHAR(20) NOT NULL,
                    complemento VARCHAR(100),
                    bairro VARCHAR(100) NOT NULL,
                    cidade VARCHAR(100) NOT NULL,
                    estado VARCHAR(2) NOT NULL,
                    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (id, usuario_id)
                )
                """
            )
        for modelo in (Anuncio, Pedido, Pagamento, Repasse, Contestacao, DestaqueAnuncio):
            modelo.__table__.create(self.engine)
        self.db = Session(self.engine, expire_on_commit=False)

        self.vendedor_id, self.outro_id = uuid4(), uuid4()
        self.categoria_id, self.endereco_id = uuid4(), uuid4()
        self.anuncio_id, self.antigo_id = uuid4(), uuid4()
        agora = datetime.now(timezone.utc)
        self.db.add_all([
            Usuario(id=self.vendedor_id, nome="Maria Silva", email="maria@example.com", senha_hash="h", status="ATIVO",
                    chave_pix_tipo="EMAIL", chave_pix="maria@example.com"),
            Usuario(id=self.outro_id, nome="João Souza", email="joao@example.com", senha_hash="h", status="ATIVO"),
            Categoria(id=self.categoria_id, nome="Pisos", status="ATIVA"),
            Endereco(id=self.endereco_id, usuario_id=self.vendedor_id, cep="01001000", logradouro="Praça da Sé",
                     numero="1", bairro="Sé", cidade="São Paulo", estado="SP"),
        ])
        self.db.flush()
        self.db.add_all([
            Anuncio(
                id=self.anuncio_id, titulo="Sobras de piso cerâmico", descricao="Quatro caixas fechadas.",
                categoria_id=self.categoria_id, vendedor_id=self.vendedor_id, endereco_id=self.endereco_id,
                preco=Decimal("120.00"), quantidade=Decimal("4"), unidade="CAIXA", status="ATIVO",
                postado_em=agora - timedelta(days=3),
            ),
            Anuncio(
                id=self.antigo_id, titulo="Torneira de metal", descricao="Peça sem uso, na caixa.",
                categoria_id=self.categoria_id, vendedor_id=self.vendedor_id, endereco_id=self.endereco_id,
                preco=Decimal("50.00"), quantidade=Decimal("1"), unidade="UNIDADE", status="ATIVO",
                postado_em=agora - timedelta(days=1),
            ),
        ])
        self.db.commit()

        self.settings = Settings(
            _env_file=None,
            database_url="sqlite://",
            mp_access_token="TEST-token",
            mp_webhook_secret_test=SEGREDO,
            mp_public_base_url="https://obra.ngrok-free.app",
            featured_ad_price=Decimal("10.00"),
            featured_ad_duration_days=7,
            featured_ad_simulated_payment=False,
        )
        self.gateway = GatewayFalso()
        self.patches = [
            patch("app.services.pagamento_pix.get_settings", return_value=self.settings),
            patch("app.services.pagamento_pix.MercadoPagoGateway", return_value=self.gateway),
            patch("app.services.destaque_anuncio.get_settings", return_value=self.settings),
            patch("app.services.destaque_anuncio.MercadoPagoGateway", return_value=self.gateway),
        ]
        for item in self.patches:
            item.start()

        app = FastAPI()
        app.include_router(destaques.router, prefix="/api/v1/destaques")
        app.include_router(anuncios.router, prefix="/api/v1/anuncios")
        app.include_router(pagamentos.webhooks_router, prefix="/api/v1/webhooks")
        app.dependency_overrides[get_db] = lambda: self.db
        self.client = TestClient(app)

    def tearDown(self):
        for item in self.patches:
            item.stop()
        self.client.close()
        self.db.close()
        self.engine.dispose()

    # ------------------------------------------------------------ auxiliares

    def checkout(self, anuncio_id=None, vendedor_id=None):
        return self.client.post(
            "/api/v1/destaques/checkout-pix",
            json={
                "anuncio_id": str(anuncio_id or self.anuncio_id),
                "vendedor_id": str(vendedor_id or self.vendedor_id),
            },
        )

    def comprar(self, anuncio_id=None):
        corpo = self.checkout(anuncio_id).json()
        externo = self.db.get(DestaqueAnuncio, UUID(corpo["id"])).pagamento_externo_id
        return corpo["id"], externo

    def webhook(self, pagamento_id):
        return self.client.post(
            f"/api/v1/webhooks/mercado-pago?data.id={pagamento_id}&type=payment",
            json={"type": "payment", "data": {"id": pagamento_id}},
            headers=assinar(pagamento_id),
        )

    def aprovar(self, pagamento_id):
        self.gateway.pagamentos[pagamento_id]["status"] = "approved"
        return self.webhook(pagamento_id)

    def anuncio(self, anuncio_id=None):
        return self.db.get(Anuncio, anuncio_id or self.anuncio_id, populate_existing=True)

    def destaque(self, destaque_id):
        return self.client.get(
            f"/api/v1/destaques/{destaque_id}", params={"vendedor_id": str(self.vendedor_id)}
        ).json()

    # ---------------------------------------------------------------- testes

    def test_preco_vem_da_configuracao(self):
        resposta = self.client.get("/api/v1/destaques/preco")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json(), {"valor": "10.00", "duracao_dias": 7, "moeda": "BRL", "simulado": False})

    def test_checkout_gera_pix_com_referencia_de_destaque(self):
        resposta = self.checkout()

        self.assertEqual(resposta.status_code, 201, resposta.text)
        corpo = resposta.json()
        self.assertEqual(corpo["status"], "AGUARDANDO_PAGAMENTO")
        self.assertEqual(corpo["status_pagamento"], "PENDENTE")
        self.assertEqual(corpo["valor"], "10.00")
        self.assertEqual(corpo["titulo_anuncio"], "Sobras de piso cerâmico")
        self.assertTrue(corpo["pix"]["qr_code"].startswith("00020126"))

        payload = self.gateway.criados[0]
        self.assertEqual(payload["payment_method_id"], "pix")
        self.assertEqual(payload["transaction_amount"], 10.0)
        self.assertEqual(payload["external_reference"], f"destaque:{corpo['id']}")
        self.assertEqual(payload["payer"]["email"], "maria@example.com")
        self.assertIn("notification_url", payload)

    def test_somente_o_vendedor_destaca(self):
        resposta = self.checkout(vendedor_id=self.outro_id)
        self.assertEqual(resposta.status_code, 403)
        self.assertEqual(self.gateway.criados, [])

    def test_anuncio_indisponivel_nao_pode_ser_destacado(self):
        anuncio = self.anuncio()
        anuncio.status = "ESGOTADO"
        self.db.commit()
        self.assertEqual(self.checkout().status_code, 409)

    def test_reaproveita_pix_valido_e_substitui_vencido(self):
        primeiro = self.checkout().json()
        repetido = self.checkout().json()
        self.assertEqual(primeiro["id"], repetido["id"])
        self.assertEqual(len(self.gateway.criados), 1)

        compra = self.db.get(DestaqueAnuncio, UUID(primeiro["id"]))
        compra.pagamento_expira_em = datetime.now(timezone.utc) - timedelta(minutes=1)
        self.db.commit()

        novo = self.checkout().json()
        self.assertNotEqual(novo["id"], primeiro["id"])
        self.assertEqual(self.destaque(primeiro["id"])["status"], "CANCELADO")

    def test_webhook_aprovado_ativa_destaque_e_ordena_listagem(self):
        destaque_id, externo = self.comprar()
        resposta = self.aprovar(externo)
        self.assertEqual(resposta.status_code, 200, resposta.text)

        corpo = self.destaque(destaque_id)
        self.assertEqual(corpo["status"], "ATIVO")
        self.assertEqual(corpo["status_pagamento"], "APROVADO")
        self.assertIsNone(corpo["pix"])
        anuncio = self.anuncio()
        self.assertTrue(anuncio.em_destaque)
        duracao = _com_fuso(anuncio.destaque_ate) - datetime.now(timezone.utc)
        self.assertGreater(duracao, timedelta(days=6, hours=23))

        lista = self.client.get("/api/v1/anuncios").json()
        # O anúncio destacado é o mais antigo, mas aparece primeiro.
        self.assertEqual(lista[0]["id"], str(self.anuncio_id))
        self.assertTrue(lista[0]["em_destaque"])
        self.assertFalse(lista[1]["em_destaque"])

    def test_webhook_repetido_nao_estende_de_novo(self):
        _, externo = self.comprar()
        self.aprovar(externo)
        fim = self.anuncio().destaque_ate
        self.webhook(externo)
        self.assertEqual(self.anuncio().destaque_ate, fim)

    def test_nova_compra_estende_destaque_vigente(self):
        _, externo = self.comprar()
        self.aprovar(externo)
        fim_primeiro = _com_fuso(self.anuncio().destaque_ate)

        segundo_id, segundo_externo = self.comprar()
        self.aprovar(segundo_externo)

        segundo = self.destaque(segundo_id)
        self.assertEqual(datetime.fromisoformat(segundo["inicia_em"]), fim_primeiro)
        self.assertEqual(_com_fuso(self.anuncio().destaque_ate), fim_primeiro + timedelta(days=7))

    def test_pagamento_aprovado_depois_do_vencimento_e_honrado(self):
        destaque_id, externo = self.comprar()
        compra = self.db.get(DestaqueAnuncio, UUID(destaque_id))
        compra.pagamento_expira_em = datetime.now(timezone.utc) - timedelta(minutes=1)
        self.db.commit()
        self.assertEqual(self.destaque(destaque_id)["status"], "CANCELADO")

        self.aprovar(externo)
        self.assertEqual(self.destaque(destaque_id)["status"], "ATIVO")
        self.assertTrue(self.anuncio().em_destaque)

    def test_valor_divergente_e_ignorado(self):
        destaque_id, externo = self.comprar()
        self.gateway.pagamentos[externo]["transaction_amount"] = 1.0
        self.aprovar(externo)
        self.assertEqual(self.destaque(destaque_id)["status"], "AGUARDANDO_PAGAMENTO")
        self.assertIsNone(self.anuncio().destaque_ate)

    def test_estorno_remove_apenas_o_tempo_nao_usufruido(self):
        _, externo = self.comprar()
        self.aprovar(externo)
        _, segundo = self.comprar()
        self.aprovar(segundo)
        fim_total = _com_fuso(self.anuncio().destaque_ate)

        self.gateway.pagamentos[segundo]["status"] = "refunded"
        self.webhook(segundo)

        self.assertEqual(_com_fuso(self.anuncio().destaque_ate), fim_total - timedelta(days=7))

        self.gateway.pagamentos[externo]["status"] = "refunded"
        self.webhook(externo)
        self.assertIsNone(self.anuncio().destaque_ate)
        self.assertFalse(self.anuncio().em_destaque)

    def test_sincronizar_consulta_o_mercado_pago(self):
        destaque_id, externo = self.comprar()
        self.gateway.pagamentos[externo]["status"] = "approved"

        resposta = self.client.post(
            f"/api/v1/destaques/{destaque_id}/sincronizar", params={"vendedor_id": str(self.vendedor_id)}
        )
        self.assertEqual(resposta.status_code, 200, resposta.text)
        self.assertEqual(resposta.json()["status"], "ATIVO")

    def test_outro_usuario_nao_consulta_a_compra(self):
        destaque_id, _ = self.comprar()
        resposta = self.client.get(f"/api/v1/destaques/{destaque_id}", params={"vendedor_id": str(self.outro_id)})
        self.assertEqual(resposta.status_code, 404)

    def test_lista_compras_do_vendedor(self):
        self.comprar()
        self.comprar(self.antigo_id)
        resposta = self.client.get("/api/v1/destaques", params={"vendedor_id": str(self.vendedor_id)})
        self.assertEqual(len(resposta.json()), 2)
        filtrada = self.client.get(
            "/api/v1/destaques",
            params={"vendedor_id": str(self.vendedor_id), "anuncio_id": str(self.antigo_id)},
        ).json()
        self.assertEqual([item["anuncio_id"] for item in filtrada], [str(self.antigo_id)])

    def test_falha_no_mercado_pago_cancela_a_compra(self):
        from app.integrations.mercado_pago import MercadoPagoErro

        self.gateway.erro_criacao = MercadoPagoErro("recusado", status_code=400)
        resposta = self.checkout()
        self.assertEqual(resposta.status_code, 502)
        compra = self.db.query(DestaqueAnuncio).one()
        self.assertEqual(compra.status, "CANCELADO")
        # Depois da falha, uma nova tentativa é permitida.
        self.gateway.erro_criacao = None
        self.assertEqual(self.checkout().status_code, 201)


    # ------------------------------------------------------- pagamento simulado

    def simular(self, destaque_id, vendedor_id=None):
        return self.client.post(
            f"/api/v1/destaques/{destaque_id}/simular-pagamento",
            params={"vendedor_id": str(vendedor_id or self.vendedor_id)},
        )

    def test_modo_simulado_nao_chama_o_mercado_pago(self):
        self.settings.featured_ad_simulated_payment = True
        self.assertTrue(self.client.get("/api/v1/destaques/preco").json()["simulado"])

        resposta = self.checkout()
        self.assertEqual(resposta.status_code, 201, resposta.text)
        corpo = resposta.json()
        self.assertTrue(corpo["simulado"])
        self.assertEqual(corpo["status"], "AGUARDANDO_PAGAMENTO")
        self.assertIn("SIMULADO", corpo["pix"]["qr_code"])
        self.assertEqual(self.gateway.criados, [])

        # Sincronizar também não consulta o Mercado Pago.
        self.client.post(f"/api/v1/destaques/{corpo['id']}/sincronizar", params={"vendedor_id": str(self.vendedor_id)})
        self.assertEqual(self.gateway.pagamentos, {})

    def test_simular_pagamento_ativa_o_destaque(self):
        self.settings.featured_ad_simulated_payment = True
        destaque_id = self.checkout().json()["id"]

        resposta = self.simular(destaque_id)
        self.assertEqual(resposta.status_code, 200, resposta.text)
        self.assertEqual(resposta.json()["status"], "ATIVO")
        self.assertIsNone(resposta.json()["pix"])
        self.assertTrue(self.anuncio().em_destaque)
        # Repetir não estende de novo.
        fim = self.anuncio().destaque_ate
        self.assertEqual(self.simular(destaque_id).status_code, 200)
        self.assertEqual(self.anuncio().destaque_ate, fim)
        self.assertEqual(self.gateway.criados, [])

    def test_simular_exige_o_vendedor_e_o_modo_ligado(self):
        self.settings.featured_ad_simulated_payment = True
        destaque_id = self.checkout().json()["id"]
        self.assertEqual(self.simular(destaque_id, self.outro_id).status_code, 404)

        self.settings.featured_ad_simulated_payment = False
        self.assertEqual(self.simular(destaque_id).status_code, 409)
        self.assertIsNone(self.anuncio().destaque_ate)

    def test_compra_real_nao_pode_ser_simulada(self):
        destaque_id = self.checkout().json()["id"]
        self.settings.featured_ad_simulated_payment = True
        self.assertEqual(self.simular(destaque_id).status_code, 409)
        self.assertIsNone(self.anuncio().destaque_ate)

    def test_pix_simulado_vencido_nao_ativa(self):
        self.settings.featured_ad_simulated_payment = True
        destaque_id = self.checkout().json()["id"]
        compra = self.db.get(DestaqueAnuncio, UUID(destaque_id))
        compra.pagamento_expira_em = datetime.now(timezone.utc) - timedelta(minutes=1)
        self.db.commit()
        self.assertEqual(self.simular(destaque_id).status_code, 409)
        self.assertIsNone(self.anuncio().destaque_ate)


if __name__ == "__main__":
    unittest.main()
