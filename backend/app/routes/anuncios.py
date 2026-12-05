from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import case, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.db.session import get_db
from app.models.anuncio import Anuncio
from app.models.categoria import Categoria
from app.models.endereco import Endereco
from app.models.enums import StatusAnuncio, StatusCategoria, StatusUsuario
from app.models.usuario import Usuario
from app.models.anuncio_imagem import AnuncioImagem
from app.schemas.anuncio import (
    AnuncioCreate,
    AnuncioImagemLista,
    AnuncioImagemResposta,
    AnuncioResponse,
    AnuncioUpdate,
)
from app.services.anuncio_imagens import AnuncioImagemService, url_publica


router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]


def buscar_anuncio_ativo(anuncio_id: UUID, db: Session) -> Anuncio:
    anuncio = db.scalar(
        select(Anuncio).where(
            Anuncio.id == anuncio_id,
            Anuncio.deletado_em.is_(None),
        )
    )
    if anuncio is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Anúncio não encontrado.",
        )
    return anuncio


def validar_categoria(categoria_id: UUID, db: Session) -> None:
    categoria = db.scalar(
        select(Categoria.id).where(
            Categoria.id == categoria_id,
            Categoria.status == StatusCategoria.ATIVA,
        )
    )
    if categoria is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Categoria ativa não encontrada.",
        )


def validar_vendedor(vendedor_id: UUID, db: Session) -> None:
    vendedor = db.scalar(
        select(Usuario.id).where(
            Usuario.id == vendedor_id,
            Usuario.status == StatusUsuario.ATIVO,
            Usuario.deletado_em.is_(None),
        )
    )
    if vendedor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendedor ativo não encontrado.",
        )


MENSAGEM_SEM_CHAVE_PIX = (
    "Cadastre sua chave Pix (e-mail ou CPF) no perfil para anunciar com preço "
    "e receber o valor das vendas."
)


def validar_chave_pix_do_vendedor(vendedor_id: UUID, db: Session) -> None:
    """Anúncios com preço são pagos via Pix à Obra Circular, que repassa ao vendedor."""
    chave = db.scalar(select(Usuario.chave_pix).where(Usuario.id == vendedor_id))
    if not chave:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=MENSAGEM_SEM_CHAVE_PIX,
        )


def validar_endereco_do_vendedor(endereco_id: UUID, vendedor_id: UUID, db: Session) -> None:
    endereco = db.scalar(
        select(Endereco.id).where(
            Endereco.id == endereco_id,
            Endereco.usuario_id == vendedor_id,
        )
    )
    if endereco is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O endereço informado não pertence ao vendedor.",
        )


def salvar(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as erro:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não foi possível salvar o anúncio. Verifique os dados enviados.",
        ) from erro


@router.post("", response_model=AnuncioResponse, status_code=status.HTTP_201_CREATED)
def cadastrar_anuncio(dados: AnuncioCreate, db: DbSession) -> Anuncio:
    """Cadastra um anúncio para um vendedor e um endereço existentes."""

    validar_vendedor(dados.vendedor_id, db)
    validar_categoria(dados.categoria_id, db)
    validar_endereco_do_vendedor(dados.endereco_id, dados.vendedor_id, db)
    if dados.preco > 0:
        validar_chave_pix_do_vendedor(dados.vendedor_id, db)

    anuncio = Anuncio(
        id=uuid4(),
        **dados.model_dump(),
        status=StatusAnuncio.ESGOTADO if dados.quantidade == 0 else StatusAnuncio.ATIVO,
    )
    db.add(anuncio)
    salvar(db)
    db.refresh(anuncio)
    return anuncio


@router.get("", response_model=list[AnuncioResponse])
def listar_anuncios(
    db: DbSession,
    categoria_id: UUID | None = None,
    vendedor_id: UUID | None = None,
    situacao: Annotated[StatusAnuncio | None, Query(alias="status")] = None,
) -> list[Anuncio]:
    """Lista anúncios não excluídos, com filtros opcionais."""

    consulta = select(Anuncio).options(joinedload(Anuncio.endereco)).where(Anuncio.deletado_em.is_(None))
    if categoria_id is not None:
        consulta = consulta.where(Anuncio.categoria_id == categoria_id)
    if vendedor_id is not None:
        consulta = consulta.where(Anuncio.vendedor_id == vendedor_id)
    if situacao is not None:
        consulta = consulta.where(Anuncio.status == situacao)

    # Anúncios com destaque pago vigente aparecem primeiro, como na versão web.
    em_destaque = case((Anuncio.destaque_ate > datetime.now(timezone.utc), 0), else_=1)
    return list(db.scalars(consulta.order_by(em_destaque, Anuncio.postado_em.desc())).all())


@router.get("/{anuncio_id}", response_model=AnuncioResponse)
def obter_anuncio(anuncio_id: UUID, db: DbSession) -> Anuncio:
    """Retorna um anúncio não excluído pelo UUID."""

    return buscar_anuncio_ativo(anuncio_id, db)


@router.patch("/{anuncio_id}", response_model=AnuncioResponse)
def editar_anuncio(anuncio_id: UUID, dados: AnuncioUpdate, db: DbSession) -> Anuncio:
    """Atualiza somente os campos informados, mantendo o vendedor imutável."""

    anuncio = buscar_anuncio_ativo(anuncio_id, db)
    alteracoes = dados.model_dump(exclude_unset=True)

    if "categoria_id" in alteracoes:
        validar_categoria(alteracoes["categoria_id"], db)
    if "endereco_id" in alteracoes:
        validar_endereco_do_vendedor(alteracoes["endereco_id"], anuncio.vendedor_id, db)
    if alteracoes.get("preco") and alteracoes["preco"] > 0:
        validar_chave_pix_do_vendedor(anuncio.vendedor_id, db)

    for campo, valor in alteracoes.items():
        setattr(anuncio, campo, valor)

    if anuncio.status == StatusAnuncio.ENCERRADO:
        anuncio.encerrado_em = anuncio.encerrado_em or datetime.now(timezone.utc)
    else:
        anuncio.encerrado_em = None
        if anuncio.quantidade == 0:
            anuncio.status = StatusAnuncio.ESGOTADO
        elif "quantidade" in alteracoes and "status" not in alteracoes:
            anuncio.status = StatusAnuncio.ATIVO

    salvar(db)
    db.refresh(anuncio)
    return anuncio


@router.delete("/{anuncio_id}", status_code=status.HTTP_204_NO_CONTENT)
def deletar_anuncio(anuncio_id: UUID, db: DbSession) -> Response:
    """Exclui logicamente um anúncio, preservando seu registro."""

    anuncio = buscar_anuncio_ativo(anuncio_id, db)
    anuncio.deletado_em = datetime.now(timezone.utc)
    salvar(db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _resposta_imagem(imagem: AnuncioImagem) -> AnuncioImagemResposta:
    return AnuncioImagemResposta(
        id=imagem.id,
        anuncio_id=imagem.anuncio_id,
        url=url_publica(imagem.chave_objeto),
        nome_original=imagem.nome_original,
        mime_type=imagem.mime_type,
        tamanho_bytes=imagem.tamanho_bytes,
        ordem=imagem.ordem,
        criado_em=imagem.criado_em,
    )


@router.post("/{anuncio_id}/imagens", response_model=AnuncioImagemLista, status_code=status.HTTP_201_CREATED)
def adicionar_imagens(
    anuncio_id: UUID,
    vendedor_id: Annotated[UUID, Form()],
    files: Annotated[list[UploadFile], File(description="Fotos JPG, PNG ou WebP")],
    db: DbSession,
) -> AnuncioImagemLista:
    """Adiciona fotos a um anúncio do vendedor. A primeira foto do anúncio vira a capa."""

    anuncio = buscar_anuncio_ativo(anuncio_id, db)
    try:
        imagens = AnuncioImagemService(db).adicionar(anuncio, vendedor_id, files)
    finally:
        for arquivo in files:
            arquivo.file.close()
    return AnuncioImagemLista(items=[_resposta_imagem(imagem) for imagem in imagens])


@router.get("/{anuncio_id}/imagens", response_model=AnuncioImagemLista)
def listar_imagens(anuncio_id: UUID, db: DbSession) -> AnuncioImagemLista:
    """Lista as fotos de um anúncio, a capa primeiro."""

    buscar_anuncio_ativo(anuncio_id, db)
    imagens = AnuncioImagemService(db).listar(anuncio_id)
    return AnuncioImagemLista(items=[_resposta_imagem(imagem) for imagem in imagens])
