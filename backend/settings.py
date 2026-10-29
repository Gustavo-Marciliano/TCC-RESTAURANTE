"""Configurações lidas do ambiente (.env). É o único arquivo que chama os.getenv."""
import os

from dotenv import load_dotenv

load_dotenv()


def _bool(nome: str, padrao: bool) -> bool:
    return os.getenv(nome, str(padrao)).strip().lower() in ("1", "true", "sim", "yes")


# --- Token / sessão ---------------------------------------------------------
SECRET_KEY = os.getenv("SECRET_KEY")  # obrigatória (validada em main.py)
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

# --- Cookies de login -------------------------------------------------------
# COOKIE_SECURE=true  -> o navegador só envia o cookie por HTTPS (use em produção).
# COOKIE_SECURE=false -> só para desenvolvimento local em http.
# COOKIE_SAMESITE: "lax" (site e API no mesmo endereço, o padrão) ou "none"
# (site hospedado em OUTRO domínio; exige COOKIE_SECURE=true).
COOKIE_SECURE = _bool("COOKIE_SECURE", True)
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax").strip().lower()
if COOKIE_SAMESITE == "none":
    COOKIE_SECURE = True  # navegadores recusam SameSite=None sem Secure

# --- Banco ------------------------------------------------------------------
# Vazio = SQLite local (banco.db). Em produção: URL do PostgreSQL.
DATABASE_URL = os.getenv("DATABASE_URL") or "sqlite:///banco.db"
if DATABASE_URL.startswith("postgres://"):  # formato antigo; o SQLAlchemy 2 exige postgresql://
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# --- CORS -------------------------------------------------------------------
# Só importa quando o site roda em outra origem (ex.: Live Server na porta 5500).
# Com cookies, a lista precisa ser explícita ("*" não funciona com credenciais).
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://127.0.0.1:5500,http://localhost:5500,http://127.0.0.1:8000,http://localhost:8000",
    ).split(",")
    if o.strip()
]

# --- Conta admin criada automaticamente se não existir nenhum admin ----------
ADMIN_NOME = os.getenv("ADMIN_NOME", "Administrador")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@restaurante.com")
ADMIN_SENHA = os.getenv("ADMIN_SENHA", "admin123")

# --- E-mail (Brevo) ---------------------------------------------------------
BREVO_API_KEY = os.getenv("BREVO_API_KEY")
EMAIL_FROM = os.getenv("EMAIL_FROM")
EMAIL_FROM_NOME = os.getenv("EMAIL_FROM_NOME", "Restaurante")
