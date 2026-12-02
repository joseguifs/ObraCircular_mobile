import tempfile
import unittest
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

from PIL import Image

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.core.config import settings
from app.models.anuncio import Anuncio
from app.models.anuncio_imagem import AnuncioImagem
from app.models.categoria import Categoria
from app.models.endereco import Endereco
from app.models.usuario import Usuario
from app.routes.anuncios import router


def foto(formato: str = "JPEG", tamanho: tuple[int, int] = (2400, 1800), exif: bool = False) -> bytes:
    imagem = Image.new("RGBA" if formato == "PNG" else "RGB", tamanho, (180, 90, 40))
    saida = BytesIO()
    if exif:
        dados_exif = Image.Exif()
        dados_exif[0x010F] = "Fabricante do telefone"  # Make
        imagem.save(saida, format=formato, exif=dados_exif)
    else:
        imagem.save(saida, format=formato)
    return saida.getvalue()



class AnunciosEndpointsTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Usuario.__table__.create(self.engine)
        Categoria.__table__.create(self.engine)
        with self.engine.begin() as conexao:
            conexao.exec_driver_sql(
                """
                CREATE TABLE enderecos (
                    id UUID PRIMARY KEY,
                    usuario_id UUID NOT NULL,
                    cep VARCHAR(8) NOT NULL,
                    logradouro VARCHAR(150) NOT NULL,
                    numero VARCHAR(20) NOT NULL,
                    complemento VARCHAR(100),
                    bairro VARCHAR(100) NOT NULL,
                    cidade VARCHAR(100) NOT NULL,
                    estado VARCHAR(2) NOT NULL,
                    criado_em DATETIME NOT NULL,
                    atualizado_em DATETIME NOT NULL,
                    UNIQUE (id, usuario_id),
                    FOREIGN KEY(usuario_id) REFERENCES usuarios (id)
                )
                """
            )
        Anuncio.__table__.create(self.engine)
        AnuncioImagem.__table__.create(self.engine)
        self.db = Session(self.engine)

        self.pasta_fotos = tempfile.TemporaryDirectory()
        self.armazenamento = patch.object(settings, "storage_path", Path(self.pasta_fotos.name))
        self.armazenamento.start()

        self.vendedor_id = uuid4()
        self.outro_vendedor_id = uuid4()
        self.categoria_id = uuid4()
        self.categoria_inativa_id = uuid4()
        self.endereco_id = uuid4()
        self.outro_endereco_id = uuid4()
        agora = datetime.now(timezone.utc)

        self.db.add_all(
            [
                Usuario(
                    id=self.vendedor_id,
                    nome="Maria Silva",
                    email="maria@example.com",
                    senha_hash="hash",
                    status="ATIVO",
                    chave_pix_tipo="CPF",
                    chave_pix="52998224725",
                ),
                Usuario(
                    id=self.outro_vendedor_id,
                    nome="João Silva",
                    email="joao@example.com",
                    senha_hash="hash",
                    status="ATIVO",
                ),
                Categoria(
                    id=self.categoria_id,
                    nome="Pisos",
                    descricao="Pisos e revestimentos",
                    status="ATIVA",
                ),
                Categoria(
                    id=self.categoria_inativa_id,
                    nome="Inativa",
                    status="INATIVA",
                ),
                Endereco(
                    id=self.endereco_id,
                    usuario_id=self.vendedor_id,
                    cep="77000000",
                    logradouro="Rua Um",
                    numero="10",
                    bairro="Centro",
                    cidade="Palmas",
                    estado="TO",
                    criado_em=agora,
                    atualizado_em=agora,
                ),
                Endereco(
                    id=self.outro_endereco_id,
                    usuario_id=self.outro_vendedor_id,
                    cep="77000001",
                    logradouro="Rua Dois",
                    numero="20",
                    bairro="Centro",
                    cidade="Palmas",
                    estado="TO",
                    criado_em=agora,
                    atualizado_em=agora,
                ),
            ]
        )
        self.db.commit()

        app = FastAPI()
        app.include_router(router, prefix="/api/v1/anuncios")
        app.dependency_overrides[get_db] = lambda: self.db
        self.client = TestClient(app)

    def tearDown(self):
        self.armazenamento.stop()
        self.pasta_fotos.cleanup()
        self.client.close()
        self.db.close()
        self.engine.dispose()

    def dados_validos(self) -> dict[str, object]:
        return {
            "titulo": "  Sobras   de piso cerâmico  ",
            "descricao": "Quatro caixas fechadas que restaram da reforma.",
            "categoria_id": str(self.categoria_id),
            "vendedor_id": str(self.vendedor_id),
            "endereco_id": str(self.endereco_id),
            "preco": 120,
            "quantidade": 4,
        }

    def cadastrar(self) -> dict[str, object]:
        resposta = self.client.post("/api/v1/anuncios", json=self.dados_validos())
        self.assertEqual(resposta.status_code, 201, resposta.text)
        return resposta.json()

    def test_criacao_listagem_e_detalhe(self):
        anuncio = self.cadastrar()
        self.assertEqual(anuncio["titulo"], "Sobras de piso cerâmico")
        self.assertEqual(anuncio["status"], "ATIVO")

        listagem = self.client.get("/api/v1/anuncios")
        self.assertEqual(listagem.status_code, 200)
        self.assertEqual([item["id"] for item in listagem.json()], [anuncio["id"]])

        detalhe = self.client.get(f"/api/v1/anuncios/{anuncio['id']}")
        self.assertEqual(detalhe.status_code, 200)
        self.assertEqual(detalhe.json()["descricao"], self.dados_validos()["descricao"])

    def test_edicao_estoque_e_encerramento(self):
        anuncio = self.cadastrar()
        url = f"/api/v1/anuncios/{anuncio['id']}"

        esgotado = self.client.patch(url, json={"quantidade": 0})
        self.assertEqual(esgotado.status_code, 200, esgotado.text)
        self.assertEqual(esgotado.json()["status"], "ESGOTADO")

        reativado = self.client.patch(url, json={"quantidade": 2})
        self.assertEqual(reativado.status_code, 200, reativado.text)
        self.assertEqual(reativado.json()["status"], "ATIVO")

        encerrado = self.client.patch(url, json={"status": "ENCERRADO"})
        self.assertEqual(encerrado.status_code, 200, encerrado.text)
        self.assertIsNotNone(encerrado.json()["encerrado_em"])

    def test_exclusao_logica(self):
        anuncio = self.cadastrar()
        url = f"/api/v1/anuncios/{anuncio['id']}"

        resposta = self.client.delete(url)
        self.assertEqual(resposta.status_code, 204)
        self.assertEqual(resposta.content, b"")
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get("/api/v1/anuncios").json(), [])

        self.db.expire_all()
        registro = self.db.get(Anuncio, UUID(str(anuncio["id"])))
        self.assertIsNotNone(registro)
        self.assertIsNotNone(registro.deletado_em)

    def test_exige_chave_pix_para_anunciar_com_preco(self):
        dados = self.dados_validos()
        dados["vendedor_id"] = str(self.outro_vendedor_id)
        dados["endereco_id"] = str(self.outro_endereco_id)
        resposta = self.client.post("/api/v1/anuncios", json=dados)
        self.assertEqual(resposta.status_code, 409, resposta.text)
        self.assertIn("chave Pix", resposta.json()["detail"])

        # Doações não envolvem pagamento, então dispensam a chave.
        dados["preco"] = 0
        doacao = self.client.post("/api/v1/anuncios", json=dados)
        self.assertEqual(doacao.status_code, 201, doacao.text)

        url = f"/api/v1/anuncios/{doacao.json()['id']}"
        self.assertEqual(self.client.patch(url, json={"preco": 50}).status_code, 409)
        self.assertEqual(self.client.patch(url, json={"quantidade": 2}).status_code, 200)

    def test_rejeita_relacionamentos_invalidos(self):
        dados = self.dados_validos()
        dados["endereco_id"] = str(self.outro_endereco_id)
        self.assertEqual(self.client.post("/api/v1/anuncios", json=dados).status_code, 400)

        dados = self.dados_validos()
        dados["categoria_id"] = str(self.categoria_inativa_id)
        self.assertEqual(self.client.post("/api/v1/anuncios", json=dados).status_code, 404)

        dados = self.dados_validos()
        dados["vendedor_id"] = str(uuid4())
        self.assertEqual(self.client.post("/api/v1/anuncios", json=dados).status_code, 404)

    def test_validacao_e_filtros(self):
        dados = self.dados_validos()
        dados.update({"titulo": "Piso", "descricao": "curta", "preco": -1})
        self.assertEqual(self.client.post("/api/v1/anuncios", json=dados).status_code, 422)

        anuncio = self.cadastrar()
        resposta = self.client.get(
            "/api/v1/anuncios",
            params={"vendedor_id": str(self.vendedor_id), "status": "ATIVO"},
        )
        self.assertEqual([item["id"] for item in resposta.json()], [anuncio["id"]])
        self.assertEqual(
            self.client.get("/api/v1/anuncios", params={"status": "ENCERRADO"}).json(),
            [],
        )

    def test_informacoes_material_e_quantidade_fracionada(self):
        dados = self.dados_validos()
        dados.update(quantidade="12.500", unidade="M2", estado_conservacao="NOVO",
                     dimensoes=" 60  ×  60 cm ", modalidade_entrega="RETIRADA_ENTREGA")
        resposta = self.client.post("/api/v1/anuncios", json=dados)
        self.assertEqual(resposta.status_code, 201, resposta.text)
        anuncio = resposta.json()
        self.assertEqual(anuncio["quantidade"], "12.500")
        self.assertEqual(anuncio["unidade"], "M2")
        self.assertEqual(anuncio["dimensoes"], "60 × 60 cm")
        url = f"/api/v1/anuncios/{anuncio['id']}"
        editado = self.client.patch(url, json={"quantidade": "0.125", "unidade": "KG",
                                             "estado_conservacao": "USADO", "dimensoes": None,
                                             "modalidade_entrega": "ENTREGA"})
        self.assertEqual(editado.status_code, 200, editado.text)
        for campo, esperado in {"quantidade": "0.125", "unidade": "KG", "estado_conservacao": "USADO",
                                "dimensoes": None, "modalidade_entrega": "ENTREGA"}.items():
            self.assertEqual(editado.json()[campo], esperado)
            self.assertEqual(self.client.get(url).json()[campo], esperado)
        self.assertEqual(self.client.patch(url, json={"quantidade": 0}).json()["status"], "ESGOTADO")
        self.assertEqual(self.client.patch(url, json={"quantidade": "0.001"}).json()["status"], "ATIVO")

    def test_compatibilidade_anuncio_sem_novos_campos(self):
        anuncio = self.cadastrar()
        self.assertEqual(anuncio["unidade"], "UNIDADE")
        self.assertEqual(anuncio["estado_conservacao"], "NAO_INFORMADO")
        self.assertEqual(anuncio["modalidade_entrega"], "A_COMBINAR")
        self.assertIsNone(anuncio["dimensoes"])

    def test_validacao_informacoes_material_no_cadastro_e_patch(self):
        anuncio = self.cadastrar()
        for campo, valor in [("unidade", "INVALIDA"), ("estado_conservacao", "INVALIDO"),
                             ("modalidade_entrega", "INVALIDA"), ("dimensoes", "a" * 201),
                             ("quantidade", "0.0001"), ("quantidade", -1),
                             ("quantidade", "1000000000000"), ("unidade", None),
                             ("estado_conservacao", None), ("modalidade_entrega", None)]:
            with self.subTest(campo=campo, valor=valor):
                dados = {**self.dados_validos(), campo: valor}
                self.assertEqual(self.client.post("/api/v1/anuncios", json=dados).status_code, 422)
                self.assertEqual(self.client.patch(f"/api/v1/anuncios/{anuncio['id']}", json={campo: valor}).status_code, 422)

    def test_cidade_corresponde_ao_endereco_do_anuncio(self):
        outro_endereco = self.db.get(Endereco, self.outro_endereco_id)
        outro_endereco.usuario_id = self.vendedor_id
        outro_endereco.cidade = "São Luís"
        outro_endereco.estado = "MA"
        self.db.commit()
        dados = {**self.dados_validos(), "endereco_id": str(self.outro_endereco_id)}
        resposta = self.client.post("/api/v1/anuncios", json=dados)
        self.assertEqual(resposta.status_code, 201, resposta.text)
        anuncio = resposta.json()
        self.assertEqual((anuncio["cidade"], anuncio["estado"]), ("São Luís", "MA"))
        for item in (self.client.get("/api/v1/anuncios").json()[0],
                     self.client.get(f"/api/v1/anuncios/{anuncio['id']}").json()):
            self.assertEqual((item["cidade"], item["estado"]), ("São Luís", "MA"))
            self.assertNotIn("logradouro", item)
            self.assertNotIn("cep", item)
    def test_filtra_por_categoria(self):
        anuncio = self.cadastrar()

        resposta = self.client.get(
            "/api/v1/anuncios",
            params={"categoria_id": str(self.categoria_id)},
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual([item["id"] for item in resposta.json()], [anuncio["id"]])

        resposta = self.client.get(
            "/api/v1/anuncios",
            params={"categoria_id": str(self.categoria_inativa_id)},
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json(), [])


    def enviar(self, anuncio_id, arquivos, vendedor_id=None):
        return self.client.post(
            f"/api/v1/anuncios/{anuncio_id}/imagens",
            data={"vendedor_id": str(vendedor_id or self.vendedor_id)},
            files=[("files", (nome, conteudo, tipo)) for nome, conteudo, tipo in arquivos],
        )

    def test_envia_fotos_e_a_primeira_vira_capa(self):
        anuncio = self.cadastrar()
        self.assertIsNone(anuncio["imagem_url"])

        resposta = self.enviar(
            anuncio["id"],
            [("piso.jpg", foto(exif=True), "image/jpeg"), ("caixa.png", foto("PNG", (800, 600)), "image/png")],
        )
        self.assertEqual(resposta.status_code, 201, resposta.text)
        itens = resposta.json()["items"]
        self.assertEqual([item["ordem"] for item in itens], [0, 1])
        self.assertTrue(all(item["url"].startswith(f"/uploads/anuncios/{anuncio['id']}/") for item in itens))
        self.assertTrue(all(item["mime_type"] == "image/jpeg" for item in itens))

        # A foto é regravada em JPEG de até 1600 px, sem os metadados EXIF do telefone.
        chave = itens[0]["url"].removeprefix("/uploads/")
        with Image.open(Path(self.pasta_fotos.name).joinpath(*chave.split("/"))) as gravada:
            self.assertEqual(gravada.format, "JPEG")
            self.assertEqual(max(gravada.size), 1600)
            self.assertEqual(len(gravada.getexif()), 0)

        detalhe = self.client.get(f"/api/v1/anuncios/{anuncio['id']}").json()
        self.assertEqual(detalhe["imagem_url"], itens[0]["url"])

        listagem = self.client.get(f"/api/v1/anuncios/{anuncio['id']}/imagens")
        self.assertEqual([item["id"] for item in listagem.json()["items"]], [item["id"] for item in itens])

        # Um novo envio continua a ordem e não troca a capa.
        mais = self.enviar(anuncio["id"], [("outra.jpg", foto(), "image/jpeg")])
        self.assertEqual(mais.json()["items"][0]["ordem"], 2)
        self.assertEqual(self.client.get(f"/api/v1/anuncios/{anuncio['id']}").json()["imagem_url"], itens[0]["url"])

    def test_somente_o_vendedor_envia_fotos(self):
        anuncio = self.cadastrar()
        resposta = self.enviar(anuncio["id"], [("piso.jpg", foto(), "image/jpeg")], self.outro_vendedor_id)
        self.assertEqual(resposta.status_code, 403)

    def test_rejeita_arquivo_que_nao_e_foto_sem_gravar_nada(self):
        anuncio = self.cadastrar()
        resposta = self.enviar(
            anuncio["id"],
            [("piso.jpg", foto(), "image/jpeg"), ("nota.pdf", b"%PDF-1.4 conteudo", "application/pdf")],
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(self.client.get(f"/api/v1/anuncios/{anuncio['id']}/imagens").json()["items"], [])
        self.assertEqual(list(Path(self.pasta_fotos.name).rglob("*.jpg")), [])

    def test_limita_quantidade_de_fotos(self):
        anuncio = self.cadastrar()
        arquivos = [(f"{i}.jpg", foto(tamanho=(64, 48)), "image/jpeg") for i in range(settings.max_anuncio_imagens + 1)]
        resposta = self.enviar(anuncio["id"], arquivos)
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("no máximo", resposta.json()["detail"])

    def test_cadastro_nao_aceita_mais_url_de_imagem(self):
        dados = self.dados_validos() | {"imagem_url": "https://example.com/piso.jpg"}
        resposta = self.client.post("/api/v1/anuncios", json=dados)
        self.assertEqual(resposta.status_code, 422)


if __name__ == "__main__":
    unittest.main()
