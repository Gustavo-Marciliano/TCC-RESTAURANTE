# pip install -r requirements.txt
# comando para rodar: uvicorn main:app --reload

import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext
from sqlalchemy.orm import sessionmaker

load_dotenv()
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES"))

bcrypt_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_schema = OAuth2PasswordBearer(tokenUrl="auth/login-form")

# ---------------------------------------------------------------------------
# Conta admin criada automaticamente caso nenhum admin exista no banco ainda.
# TROQUE ESSA SENHA (rota PUT /auth/me/senha) assim que fizer o primeiro login!
# ---------------------------------------------------------------------------
ADMIN_PADRAO = {
    "nome": "Administrador",
    "email": "admin@restaurante.com",
    "senha": "admin123",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # import feito aqui dentro (e não lá em cima) pra evitar import circular,
    # já que models/dependencies/rotas importam coisas deste main.py
    from constants import ADMIN, COMANDA_LIVRE, TOTAL_COMANDAS
    from models import Base, Comanda, Usuario, db

    # cria as tabelas que ainda não existirem (não substitui o alembic,
    # é só uma rede de segurança pra quando o banco não existe ainda)
    Base.metadata.create_all(bind=db)

    Session = sessionmaker(bind=db)
    session = Session()
    try:
        admin_existente = session.query(Usuario).filter(Usuario.tipo == ADMIN).first()
        if not admin_existente:
            admin = Usuario(
                nome=ADMIN_PADRAO["nome"],
                email=ADMIN_PADRAO["email"],
                senha=bcrypt_context.hash(ADMIN_PADRAO["senha"]),
                ativo=1,
                tipo=ADMIN,
            )
            session.add(admin)
            print("=" * 64)
            print("Nenhuma conta admin encontrada. Conta admin padrão criada:")
            print(f"  email: {ADMIN_PADRAO['email']}")
            print(f"  senha: {ADMIN_PADRAO['senha']}")
            print("-> Troque essa senha assim que possível!")
            print("=" * 64)

        if session.query(Comanda).count() == 0:
            for numero in range(1, TOTAL_COMANDAS + 1):
                session.add(Comanda(numero=numero, status=COMANDA_LIVRE))
            print(f"{TOTAL_COMANDAS} comandas criadas automaticamente (nº 1 a {TOTAL_COMANDAS}).")

        session.commit()
    finally:
        session.close()

    yield


app = FastAPI(title="API Restaurante", version="2.0.0", lifespan=lifespan)

# ---------------------------------------------------------------------------
# CORS - liberado para o frontend (que roda em outra origem/porta) conseguir
# chamar a API pelo navegador. Não altera nenhuma regra de negócio, só
# permite a comunicação entre origens diferentes.
# Em produção, troque allow_origins=["*"] pelo domínio real do frontend.
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def raiz():
    return {"mensagem": "API do restaurante funcionando"}


from auth_routes import auth_router
from comandas_routes import comanda_router
from mesas_routes import mesa_router
from order_routes import order_router
from produtos_routes import produto_router
from reservas_routes import reserva_router

app.include_router(auth_router)
app.include_router(mesa_router)
app.include_router(reserva_router)
app.include_router(produto_router)
app.include_router(comanda_router)
app.include_router(order_router)

# rest APIs
    # GET    -> leitura/pegar
    # POST   -> enviar/criar
    # PUT    -> edição
    # DELETE -> deletar
