"""Conexão com o banco, sessão por requisição e a Base dos modelos."""
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from settings import DATABASE_URL

# check_same_thread só existe (e só é necessário) no SQLite
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

db = create_engine(DATABASE_URL, connect_args=_connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=db)
Base = declarative_base()


def pegar_sessao():
    """Dependência do FastAPI: uma sessão por requisição, sempre fechada no fim."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
