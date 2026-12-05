import sys
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


try:
    engine = create_engine(
        settings.database_url,
        pool_pre_ping=True,
    )
except ModuleNotFoundError as erro:
    # Acontece ao rodar o `uvicorn` do Python global, fora do venv do projeto:
    # o driver do PostgreSQL (psycopg) só está instalado no venv.
    raise RuntimeError(
        f"O driver do banco ({erro.name}) não está instalado neste Python ({sys.executable}). "
        "Ative o venv antes de iniciar a API (.\\venv\\Scripts\\Activate.ps1) e use "
        "`python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`, "
        "ou instale as dependências com `python -m pip install -r requirements.txt`."
    ) from erro

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
