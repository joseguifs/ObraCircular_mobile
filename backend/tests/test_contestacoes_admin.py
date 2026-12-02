import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.security import gerar_hash_senha
from app.db.session import get_db
from app.models.anuncio import Anuncio
from app.models.anuncio_pergunta import AnuncioPergunta
from app.models.categoria import Categoria
from app.models.contestacao import Contestacao
from app.models.pagamento import Pagamento
from app.models.pedido import Pedido
from app.models.repasse import Repasse
from app.models.sessao_admin import SessaoAdmin
from app.models.usuario import Usuario
from app.routes import contestacoes
from app.routes.admin import router

SENHA = "Senha12345"
URL = "/api/v1/admin"
JUSTIFICATIVA = "As fotos mostram as telhas quebradas na entrega."


class ContestacoesAdminTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        for modelo in (Usuario, Categoria, Anuncio, AnuncioPergunta, SessaoAdmin, Pedido, Pagamento, Repasse,
                       Contestacao):
            modelo.__table__.create(self.engine)
        self.db = Session(self.engine, expire_on_commit=False)

        self.admin_id, self.vendedor_id, self.comprador_id = uuid4(), uuid4(), uuid4()
        self.db.add_all([
            Usuario(id=self.admin_id, nome="Ana Admin", email="admin@example.com",
                    senha_hash=gerar_hash_senha(SENHA), papel="ADMIN", status="ATIVO"),
            Usuario(id=self.vendedor_id, nome="Maria Silva", email="maria@example.com", senha_hash="h",
                    chave_pix_tipo="EMAIL", chave_pix="maria@example.com", status="ATIVO"),
            Usuario(id=self.comprador_id, nome="João Souza", email="joao@example.com", senha_hash="h",
                    telefone="+5563999998888", status="ATIVO"),
        ])
        self.db.commit()
        self.agora = datetime.now(timezone.utc)

        settings = Settings(_env_file=None, database_url="sqlite://")
        self.patches = [patch(f"app.services.{modulo}.get_settings", return_value=settings)
                        for modulo in ("repasses", "contestacoes")]
        for item in self.patches:
            item.start()

        app = FastAPI()
        app.include_router(router, prefix="/api/v1/admin")
        app.include_router(contestacoes.router, prefix="/api/v1/pedidos")
        app.dependency_overrides[get_db] = lambda: self.db
        self.client = TestClient(app)
        resposta = self.client.post(f"{URL}/login", json={"email": "admin@example.com", "senha": SENHA})
        self.cabecalho = {"Authorization": f"Bearer {resposta.json()['token']}"}

    def tearDown(self):
        for item in self.patches:
            item.stop()
        self.client.close()
        self.db.close()
        self.engine.dispose()

    def contestar(self, entregue=False, aberta_ha=timedelta(hours=1), status="ABERTA"):
        """Pedido pago (e opcionalmente entregue) com uma contestação do comprador."""
        anuncio_id, pedido_id, contestacao_id = uuid4(), uuid4(), uuid4()
        pago_em = self.agora - timedelta(days=2)
        self.db.add(Anuncio(
            id=anuncio_id, titulo="Telhas cerâmicas", descricao="Lote com 200 telhas.",
            categoria_id=uuid4(), vendedor_id=self.vendedor_id, endereco_id=uuid4(),
            preco=Decimal("300.00"), quantidade=Decimal("0"), unidade="UNIDADE", status="ESGOTADO",
        ))
        self.db.flush()
        self.db.add(Pedido(
            id=pedido_id, comprador_id=self.comprador_id, anuncio_id=anuncio_id, titulo="Telhas cerâmicas",
            quantidade=Decimal("200"), unidade="UNIDADE", valor_total=Decimal("300.00"), status="PAGO",
            criado_em=pago_em, atualizado_em=pago_em, expira_em=pago_em + timedelta(minutes=30), pago_em=pago_em,
            entregue_em=self.agora - timedelta(days=1) if entregue else None,
        ))
        self.db.flush()
        self.db.add(Pagamento(
            id=uuid4(), pedido_id=pedido_id, pagamento_externo_id=f"mp-{pedido_id.hex[:8]}", valor=Decimal("300.00"),
            status="APROVADO", criado_em=pago_em, atualizado_em=pago_em, aprovado_em=pago_em,
        ))
        self.db.add(Contestacao(
            id=contestacao_id, pedido_id=pedido_id, comprador_id=self.comprador_id, motivo="PRODUTO_DANIFICADO",
            descricao="30 telhas chegaram quebradas.", status=status, criado_em=self.agora - aberta_ha,
            resolucao=None if status == "ABERTA" else "Sem provas do problema.",
            atualizado_em=self.agora - aberta_ha,
        ))
        self.db.commit()
        return contestacao_id, pedido_id

    def decidir(self, contestacao_id, status="ACEITA", resolucao=JUSTIFICATIVA, cabecalho=None):
        return self.client.post(
            f"{URL}/contestacoes/{contestacao_id}/decisao",
            json={"status": status, "resolucao": resolucao},
            headers=self.cabecalho if cabecalho is None else cabecalho,
        )

    def registrar(self, contestacao_id, observacao=None):
        return self.client.post(
            f"{URL}/reembolsos/{contestacao_id}/registrar",
            json={"observacao": observacao} if observacao else None,
            headers=self.cabecalho,
        )

    def listar(self, caminho, status):
        params = {"status": status} if status else {}
        resposta = self.client.get(f"{URL}/{caminho}", params=params, headers=self.cabecalho)
        self.assertEqual(resposta.status_code, 200, resposta.text)
        return resposta.json()

    def resumo(self):
        return self.client.get(f"{URL}/resumo", headers=self.cabecalho).json()["contestacoes"]

    def test_lista_as_aguardando_analise_das_mais_antigas_para_as_mais_novas(self):
        recente, _ = self.contestar(aberta_ha=timedelta(hours=1))
        antiga, pedido_id = self.contestar(aberta_ha=timedelta(days=1))
        self.contestar(status="RECUSADA")

        itens = self.listar("contestacoes", "AGUARDANDO_ANALISE")
        self.assertEqual([item["id"] for item in itens], [str(antiga), str(recente)])
        item = itens[0]
        self.assertEqual(item["comprador_nome"], "João Souza")
        self.assertEqual(item["vendedor_nome"], "Maria Silva")
        self.assertEqual(item["pagamento_externo_id"], f"mp-{pedido_id.hex[:8]}")
        self.assertEqual(item["motivo"], "PRODUTO_DANIFICADO")
        self.assertEqual(len(self.listar("contestacoes", "RECUSADA")), 1)
        self.assertEqual(self.resumo(), {"aguardando_analise": 2, "reembolsos_pendentes": 0})
        self.assertEqual(self.client.get(f"{URL}/contestacoes").status_code, 401)

    def test_aceitar_coloca_na_fila_de_reembolsos_e_mantem_o_repasse_bloqueado(self):
        contestacao_id, pedido_id = self.contestar()
        resposta = self.decidir(contestacao_id, resolucao=f"  {JUSTIFICATIVA}  ")
        self.assertEqual(resposta.status_code, 200, resposta.text)
        corpo = resposta.json()
        self.assertEqual(corpo["status"], "ACEITA")
        self.assertEqual(corpo["resolucao"], JUSTIFICATIVA)
        self.assertEqual(corpo["resolvida_por"], str(self.admin_id))
        self.assertIsNotNone(corpo["resolvida_em"])

        self.assertEqual([item["id"] for item in self.listar("reembolsos", "PENDENTE")], [str(contestacao_id)])
        self.assertEqual(self.resumo(), {"aguardando_analise": 0, "reembolsos_pendentes": 1})
        # Aceita continua ativa: o valor não pode ir para o vendedor.
        self.assertEqual(self.client.post(f"{URL}/repasses/{pedido_id}/pagar", headers=self.cabecalho).status_code, 409)
        # O comprador vê a justificativa no histórico.
        historico = self.client.get(f"/api/v1/pedidos/{pedido_id}/contestacoes",
                                    params={"comprador_id": str(self.comprador_id)}).json()
        self.assertEqual(historico["items"][0]["resolucao"], JUSTIFICATIVA)

    def test_recusar_libera_o_repasse(self):
        contestacao_id, pedido_id = self.contestar()
        self.assertEqual(self.decidir(contestacao_id, status="RECUSADA").json()["status"], "RECUSADA")
        self.assertEqual(self.listar("reembolsos", None), [])
        self.assertEqual(self.client.post(f"{URL}/repasses/{pedido_id}/pagar", headers=self.cabecalho).status_code, 200)

    def test_preserva_a_primeira_decisao_e_valida_os_dados(self):
        contestacao_id, _ = self.contestar()
        for dados in ({"status": "RESOLVIDA"}, {"resolucao": "ok"}, {"resolucao": "a" * 2001}):
            with self.subTest(dados=dados):
                self.assertEqual(self.decidir(contestacao_id, **dados).status_code, 422)
        self.assertEqual(self.decidir(uuid4()).status_code, 404)
        self.assertEqual(self.decidir(contestacao_id, cabecalho={}).status_code, 401)

        self.assertEqual(self.decidir(contestacao_id).status_code, 200)
        repetida = self.decidir(contestacao_id, status="RECUSADA")
        self.assertEqual(repetida.status_code, 409)
        self.assertEqual(self.db.get(Contestacao, contestacao_id).status, "ACEITA")

    def test_registrar_reembolso_conclui_a_contestacao_e_devolve_o_lote_nao_entregue(self):
        contestacao_id, pedido_id = self.contestar(entregue=False)
        self.assertEqual(self.registrar(contestacao_id).status_code, 409)  # ainda não aceita
        self.decidir(contestacao_id)

        resposta = self.registrar(contestacao_id, observacao="  Estorno 123  ")
        self.assertEqual(resposta.status_code, 200, resposta.text)
        corpo = resposta.json()
        self.assertEqual(corpo["status"], "RESOLVIDA")
        self.assertEqual(corpo["pedido_status"], "REEMBOLSADO")
        self.assertEqual(corpo["reembolsado_por"], str(self.admin_id))
        self.assertEqual(corpo["reembolso_observacao"], "Estorno 123")

        pagamento = self.db.scalar(select(Pagamento).where(Pagamento.pedido_id == pedido_id))
        self.assertEqual(pagamento.status, "REEMBOLSADO")
        anuncio = self.db.get(Anuncio, self.db.get(Pedido, pedido_id).anuncio_id)
        self.assertEqual((anuncio.status, anuncio.quantidade), ("ATIVO", Decimal("200")))

        self.assertEqual(self.listar("reembolsos", "PENDENTE"), [])
        self.assertEqual([item["id"] for item in self.listar("reembolsos", "FEITO")], [str(contestacao_id)])
        self.assertEqual(self.resumo(), {"aguardando_analise": 0, "reembolsos_pendentes": 0})
        self.assertEqual(self.registrar(contestacao_id).status_code, 409)

    def test_lote_entregue_nao_volta_para_a_vitrine(self):
        contestacao_id, pedido_id = self.contestar(entregue=True)
        self.decidir(contestacao_id)
        self.assertEqual(self.registrar(contestacao_id).status_code, 200)
        pedido = self.db.get(Pedido, pedido_id)
        self.assertEqual(pedido.status, "REEMBOLSADO")
        self.assertIsNotNone(pedido.entregue_em)
        self.assertEqual(self.db.get(Anuncio, pedido.anuncio_id).status, "ESGOTADO")

    def test_aceitar_pedido_ja_reembolsado_conclui_na_hora(self):
        contestacao_id, pedido_id = self.contestar()
        self.db.get(Pedido, pedido_id).status = "REEMBOLSADO"
        self.db.commit()
        corpo = self.decidir(contestacao_id).json()
        self.assertEqual(corpo["status"], "RESOLVIDA")
        self.assertIsNotNone(corpo["reembolsado_em"])
        self.assertEqual(self.listar("reembolsos", "PENDENTE"), [])


if __name__ == "__main__":
    unittest.main()
