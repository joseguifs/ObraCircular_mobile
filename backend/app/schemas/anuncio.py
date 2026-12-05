from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import EstadoConservacao, ModalidadeEntrega, StatusAnuncio, UnidadeMaterial


class AnuncioBase(BaseModel):
    titulo: str = Field(min_length=5, max_length=150)
    descricao: str = Field(min_length=20, max_length=5000)
    categoria_id: UUID
    endereco_id: UUID
    preco: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    quantidade: Decimal = Field(ge=0, max_digits=15, decimal_places=3)
    unidade: UnidadeMaterial = UnidadeMaterial.UNIDADE
    estado_conservacao: EstadoConservacao = EstadoConservacao.NAO_INFORMADO
    dimensoes: str | None = Field(default=None, max_length=200)
    modalidade_entrega: ModalidadeEntrega = ModalidadeEntrega.A_COMBINAR

    model_config = ConfigDict(extra="forbid")

    @field_validator("dimensoes", mode="before")
    @classmethod
    def normalizar_dimensoes(cls, valor: object) -> object:
        return (" ".join(valor.split()) or None) if isinstance(valor, str) else valor

    @field_validator("titulo", "descricao", mode="before")
    @classmethod
    def normalizar_texto(cls, valor: object) -> object:
        if isinstance(valor, str):
            return " ".join(valor.split())
        return valor


class AnuncioCreate(AnuncioBase):
    vendedor_id: UUID


class AnuncioUpdate(BaseModel):
    titulo: str | None = Field(default=None, min_length=5, max_length=150)
    descricao: str | None = Field(default=None, min_length=20, max_length=5000)
    categoria_id: UUID | None = None
    endereco_id: UUID | None = None
    preco: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    quantidade: Decimal | None = Field(default=None, ge=0, max_digits=15, decimal_places=3)
    unidade: UnidadeMaterial | None = None
    estado_conservacao: EstadoConservacao | None = None
    dimensoes: str | None = Field(default=None, max_length=200)
    modalidade_entrega: ModalidadeEntrega | None = None
    status: StatusAnuncio | None = None

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def rejeitar_nulos_obrigatorios(cls, dados: object) -> object:
        if isinstance(dados, dict):
            for campo in (
                "titulo",
                "descricao",
                "categoria_id",
                "endereco_id",
                "preco",
                "quantidade",
                "status",
                "unidade",
                "estado_conservacao",
                "modalidade_entrega",
            ):
                if campo in dados and dados[campo] is None:
                    raise ValueError(f"o campo {campo} não pode ser nulo")
        return dados

    @field_validator("dimensoes", mode="before")
    @classmethod
    def normalizar_dimensoes(cls, valor: object) -> object:
        return (" ".join(valor.split()) or None) if isinstance(valor, str) else valor

    @field_validator("titulo", "descricao", mode="before")
    @classmethod
    def normalizar_texto(cls, valor: object) -> object:
        if isinstance(valor, str):
            return " ".join(valor.split())
        return valor


class AnuncioImagemResposta(BaseModel):
    """Foto de um anúncio. A url é relativa ao backend (ex.: /uploads/anuncios/...)."""

    id: UUID
    anuncio_id: UUID
    url: str
    nome_original: str
    mime_type: str
    tamanho_bytes: int
    ordem: int
    criado_em: datetime


class AnuncioImagemLista(BaseModel):
    items: list[AnuncioImagemResposta]


class AnuncioResponse(BaseModel):
    """Dados de um anúncio retornados pela API.

    imagem_url é a capa: a primeira foto enviada (URL relativa a /uploads) ou,
    em anúncios antigos, o link informado antes do envio de fotos.
    """

    id: UUID
    titulo: str
    descricao: str
    categoria_id: UUID
    vendedor_id: UUID
    endereco_id: UUID
    preco: Decimal
    imagem_url: str | None
    quantidade: Decimal
    unidade: UnidadeMaterial
    estado_conservacao: EstadoConservacao
    dimensoes: str | None
    modalidade_entrega: ModalidadeEntrega
    cidade: str
    estado: str
    status: StatusAnuncio
    postado_em: datetime
    atualizado_em: datetime
    encerrado_em: datetime | None
    # Fim do destaque pago vigente (nulo se o anúncio nunca foi destacado).
    destaque_ate: datetime | None = None
    em_destaque: bool = False

    model_config = ConfigDict(from_attributes=True)
