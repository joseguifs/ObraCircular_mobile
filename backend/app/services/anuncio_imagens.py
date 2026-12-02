"""Fotos dos anúncios: validação, gravação em disco e registro no banco.

Segue o modelo da versão web (tabela anuncio_imagens, arquivos servidos em /uploads),
com uma diferença: toda foto é regravada em JPEG de até 1600 px. Isso deixa os
arquivos leves para o celular e descarta os metadados EXIF, que em fotos tiradas
no telefone costumam trazer a localização GPS de onde o vendedor estava.
"""

import warnings
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.anuncio import Anuncio
from app.models.anuncio_imagem import AnuncioImagem
from app.models.enums import StatusAnuncio

LADO_MAXIMO = 1600
QUALIDADE_JPEG = 85
MAX_PIXELS = 60_000_000
FORMATOS_ACEITOS = {"JPEG", "PNG", "WEBP"}
PREFIXO_URL = "/uploads"


def url_publica(chave_objeto: str) -> str:
    return f"{PREFIXO_URL}/{chave_objeto}"


@dataclass(frozen=True)
class ImagemProcessada:
    conteudo: bytes


def processar_imagem(conteudo: bytes) -> ImagemProcessada:
    """Confere que é uma foto JPEG, PNG ou WebP íntegra e a regrava em JPEG sem EXIF."""
    erro = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Envie fotos JPG, PNG ou WebP válidas.",
    )
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(conteudo)) as original:
                if original.format not in FORMATOS_ACEITOS:
                    raise erro
                if original.width * original.height > MAX_PIXELS:
                    raise erro
                original.verify()
            with Image.open(BytesIO(conteudo)) as original:
                # Em JPEG, decodifica já reduzido: bem mais rápido para fotos grandes.
                original.draft("RGB", (LADO_MAXIMO, LADO_MAXIMO))
                imagem = ImageOps.exif_transpose(original)
                imagem.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
                if imagem.mode in ("RGBA", "LA", "P"):
                    imagem = imagem.convert("RGBA")
                    fundo = Image.new("RGB", imagem.size, (255, 255, 255))
                    fundo.paste(imagem, mask=imagem.getchannel("A"))
                    imagem = fundo
                saida = BytesIO()
                imagem.convert("RGB").save(saida, format="JPEG", quality=QUALIDADE_JPEG, optimize=True)
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError,
            Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise erro from None
    return ImagemProcessada(conteudo=saida.getvalue())


class AnuncioImagemService:
    def __init__(self, db: Session, diretorio: Path | None = None) -> None:
        self.db = db
        self.diretorio = diretorio or settings.storage_path
        self.max_imagens = settings.max_anuncio_imagens
        self.max_bytes = settings.max_imagem_bytes

    def listar(self, anuncio_id: UUID) -> list[AnuncioImagem]:
        return list(
            self.db.scalars(
                select(AnuncioImagem)
                .where(AnuncioImagem.anuncio_id == anuncio_id)
                .order_by(AnuncioImagem.ordem)
            ).all()
        )

    def adicionar(self, anuncio: Anuncio, vendedor_id: UUID, arquivos: list[UploadFile]) -> list[AnuncioImagem]:
        if anuncio.vendedor_id != vendedor_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Somente o vendedor pode adicionar fotos a este anúncio.",
            )
        if anuncio.status == StatusAnuncio.ENCERRADO:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Anúncios encerrados não podem receber fotos.",
            )
        if not arquivos:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Selecione ao menos uma foto.")

        proxima_ordem = self.db.scalar(
            select(func.coalesce(func.max(AnuncioImagem.ordem) + 1, 0)).where(
                AnuncioImagem.anuncio_id == anuncio.id
            )
        )
        if proxima_ordem + len(arquivos) > self.max_imagens:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cada anúncio pode ter no máximo {self.max_imagens} fotos.",
            )

        # Valida todas antes de gravar qualquer uma: ou entram todas, ou nenhuma.
        processadas: list[tuple[str, ImagemProcessada]] = []
        for arquivo in arquivos:
            conteudo = arquivo.file.read(self.max_bytes + 1)
            if len(conteudo) > self.max_bytes:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cada foto deve ter no máximo {self.max_bytes // (1024 * 1024)} MB.",
                )
            nome = Path(arquivo.filename or "foto").name[:255] or "foto"
            processadas.append((nome, processar_imagem(conteudo)))

        gravados: list[Path] = []
        try:
            imagens: list[AnuncioImagem] = []
            for deslocamento, (nome, processada) in enumerate(processadas):
                chave = f"anuncios/{anuncio.id}/{uuid4()}.jpg"
                destino = self.diretorio.joinpath(*chave.split("/"))
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(processada.conteudo)
                gravados.append(destino)
                imagens.append(
                    AnuncioImagem(
                        id=uuid4(),
                        anuncio_id=anuncio.id,
                        chave_objeto=chave,
                        nome_original=nome,
                        mime_type="image/jpeg",
                        tamanho_bytes=len(processada.conteudo),
                        ordem=proxima_ordem + deslocamento,
                    )
                )
            self.db.add_all(imagens)
            # A capa (ordem 0) também fica em anuncios.imagem_url, que as listagens já usam.
            if proxima_ordem == 0:
                anuncio.imagem_url = url_publica(imagens[0].chave_objeto)
            self.db.commit()
        except Exception:
            self.db.rollback()
            for caminho in gravados:
                caminho.unlink(missing_ok=True)
            raise

        for imagem in imagens:
            self.db.refresh(imagem)
        return imagens
