"""Senhas, tokens JWT e cookies de sessão."""
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from fastapi import Response
from jose import JWTError, jwt

import settings

ACESSO = "access"
RENOVACAO = "refresh"

COOKIE_ACESSO = "access_token"
COOKIE_RENOVACAO = "refresh_token"
# O refresh token só viaja para as rotas /auth/*, nunca para o resto da API.
_PATH_RENOVACAO = "/auth"


# ---------------------------------------------------------------------------
# Senhas (bcrypt só olha os 72 primeiros bytes; cortamos explicitamente)
# ---------------------------------------------------------------------------
def gerar_hash(senha: str) -> str:
    return bcrypt.hashpw(senha.encode()[:72], bcrypt.gensalt()).decode()


def verificar_senha(senha: str, hash_salvo: str) -> bool:
    try:
        return bcrypt.checkpw(senha.encode()[:72], hash_salvo.encode())
    except ValueError:  # hash salvo inválido
        return False


# ---------------------------------------------------------------------------
# Tokens: o campo "type" impede usar um refresh token como access token
# ---------------------------------------------------------------------------
def criar_token(id_usuario: int, tipo: str = ACESSO) -> str:
    duracao = (
        timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        if tipo == ACESSO
        else timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    payload = {"sub": str(id_usuario), "type": tipo, "exp": datetime.now(timezone.utc) + duracao}
    return jwt.encode(payload, settings.SECRET_KEY, settings.ALGORITHM)


def ler_token(token: Optional[str], tipo_esperado: str) -> Optional[int]:
    """Devolve o id do usuário se o token for válido e do tipo esperado; senão None."""
    if not token:
        return None
    try:
        dados = jwt.decode(token, settings.SECRET_KEY, [settings.ALGORITHM])
        if dados.get("type") != tipo_esperado:
            return None
        return int(dados["sub"])
    except (JWTError, KeyError, ValueError, TypeError):
        return None


# ---------------------------------------------------------------------------
# Cookies (HttpOnly: o JavaScript da página não consegue ler o token)
# ---------------------------------------------------------------------------
def _opcoes_cookie() -> dict:
    return {"httponly": True, "secure": settings.COOKIE_SECURE, "samesite": settings.COOKIE_SAMESITE}


def definir_cookie_acesso(response: Response, id_usuario: int) -> None:
    response.set_cookie(
        COOKIE_ACESSO,
        criar_token(id_usuario, ACESSO),
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
        **_opcoes_cookie(),
    )


def definir_cookies_sessao(response: Response, id_usuario: int) -> None:
    definir_cookie_acesso(response, id_usuario)
    response.set_cookie(
        COOKIE_RENOVACAO,
        criar_token(id_usuario, RENOVACAO),
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path=_PATH_RENOVACAO,
        **_opcoes_cookie(),
    )


def apagar_cookies_sessao(response: Response) -> None:
    response.delete_cookie(COOKIE_ACESSO, path="/", **_opcoes_cookie())
    response.delete_cookie(COOKIE_RENOVACAO, path=_PATH_RENOVACAO, **_opcoes_cookie())
