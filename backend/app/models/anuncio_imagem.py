import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, SmallInteger, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AnuncioImagem(Base):
    """Foto enviada pelo vendedor. A de ordem 0 é a capa do anúncio.

    Mesma estrutura da tabela anuncio_imagens da versão web: o arquivo fica no
    armazenamento (chave_objeto) e o banco guarda só os metadados.
    """

    __tablename__ = "anuncio_imagens"
    __table_args__ = (
        UniqueConstraint("chave_objeto", name="uq_anuncio_imagens_chave_objeto"),
        UniqueConstraint("anuncio_id", "ordem", name="uq_anuncio_imagens_anuncio_ordem"),
        CheckConstraint("tamanho_bytes > 0", name="tamanho"),
        CheckConstraint("ordem >= 0", name="ordem"),
        Index("ix_anuncio_imagens_anuncio_id", "anuncio_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    anuncio_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("anuncios.id", name="fk_anuncio_imagens_anuncio", ondelete="CASCADE"),
        nullable=False,
    )
    chave_objeto: Mapped[str] = mapped_column(Text, nullable=False)
    nome_original: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    tamanho_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    ordem: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
