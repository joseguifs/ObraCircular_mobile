from fastapi import FastAPI # pyright: ignore[reportMissingImports]
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from app.core.config import settings
from app.routes.router import api_router


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


class ArquivosImutaveis(StaticFiles):
    """Serve as fotos enviadas com cache longo.

    Cada foto recebe um nome único (uuid4) e nunca é sobrescrita, então o app pode
    guardá-la sem perguntar de novo ao servidor. Erros (como 404) ficam sem cache.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        resposta = await super().get_response(path, scope)
        if resposta.status_code in (200, 304):
            resposta.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return resposta


# A pasta das fotos é criada na inicialização: sem ela o StaticFiles responde 500 em vez de 404.
settings.storage_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", ArquivosImutaveis(directory=settings.storage_path), name="uploads")
