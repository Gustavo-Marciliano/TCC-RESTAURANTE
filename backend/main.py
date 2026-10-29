# pip install -r requirements.txt
# Rodar (dentro da pasta backend):  uvicorn main:app --reload
# Site em http://127.0.0.1:8000 e documentação da API em /docs
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

import settings
from auth_routes import auth_router
from bootstrap import criar_dados_iniciais
from comandas_routes import comanda_router
from mesas_routes import mesa_router
from order_routes import order_router
from produtos_routes import produto_router
from reservas_routes import reserva_router

logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")

if not settings.SECRET_KEY:
    raise RuntimeError("SECRET_KEY não definida. Copie .env.example para .env e preencha.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    criar_dados_iniciais()
    yield


app = FastAPI(title="API Restaurante", version="2.1.0", lifespan=lifespan)

# CORS só é necessário quando o site roda em outra origem (ex.: Live Server na
# porta 5500). Em produção, site e API saem do mesmo endereço. Como o login usa
# cookies, a lista de origens é explícita (settings.CORS_ORIGINS).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/saude")
async def saude():
    """Verificação de saúde (usada pelo Render)."""
    return {"mensagem": "API do restaurante funcionando"}


for router in (auth_router, mesa_router, reserva_router, produto_router, comanda_router, order_router):
    app.include_router(router)

# O próprio backend serve o site (pasta frontend). O mount em "/" responde por
# qualquer endereço que as rotas acima não reconheceram, então vem por último.
_BASE_DIR = Path(__file__).resolve().parent
_PASTA_SITE = next(
    (p for p in (_BASE_DIR.parent / "frontend", _BASE_DIR / "frontend") if (p / "index.html").is_file()),
    None,
)

if _PASTA_SITE:

    @app.get("/painel", include_in_schema=False)
    async def atalho_painel():
        return RedirectResponse("/painel.html")

    app.mount("/", StaticFiles(directory=_PASTA_SITE, html=True), name="site")
else:
    logging.getLogger(__name__).warning("Pasta 'frontend' não encontrada; subindo só a API.")

    @app.get("/", include_in_schema=False)
    async def raiz():
        return {"mensagem": "API do restaurante funcionando"}
