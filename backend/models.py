import os
from datetime import datetime

from dotenv import load_dotenv
from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Boolean,
    create_engine
)
from sqlalchemy.orm import declarative_base, relationship

from constants import (
    ATIVO,
    CLIENTE,
    COMANDA_LIVRE,
    MESA_DISPONIVEL,
    PEDIDO_PENDENTE,
    PRATO,
    RESERVA_ATIVA
)

load_dotenv()

# ============================================================
# CONEXÃO COM O BANCO DE DADOS
# ============================================================

DATABASE_URL = os.getenv("DATABASE_URL")

# Se DATABASE_URL existir:
#     usa PostgreSQL
#
# Se não existir:
#     usa SQLite local (banco.db)
if not DATABASE_URL:
    DATABASE_URL = "sqlite:///banco.db"

# check_same_thread é necessário somente para SQLite
connect_args = {}

if DATABASE_URL.startswith("sqlite"):
    connect_args = {
        "check_same_thread": False
    }

# Cria a conexão
db = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True
)

# ============================================================
# BASE DO SQLALCHEMY
# ============================================================

Base = declarative_base()

class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nome = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    senha = Column(String(200), nullable=False)
    ativo = Column(Integer, default=ATIVO, nullable=False)
    tipo = Column(Integer, default=CLIENTE, nullable=False)
    codigo_reset = Column(String(6), nullable=True)
    codigo_reset_expira = Column(DateTime, nullable=True)

    cliente = relationship(
        "Clientes",
        back_populates="usuario",
        uselist=False,
        cascade="all, delete-orphan"
    )

    def __init__(
        self,
        nome,
        email,
        senha,
        ativo=ATIVO,
        tipo=CLIENTE
    ):
        self.nome = nome
        self.email = email
        self.senha = senha
        self.ativo = ativo
        self.tipo = tipo
        
class Mesas(Base):
    __tablename__ = "mesas"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    numero = Column("numero", Integer, unique=True, nullable=False)
    capacidade = Column("capacidade", Integer, nullable=False)
    # 1 = disponível / 0 = reservada
    status = Column("status", Integer, default=MESA_DISPONIVEL, nullable=False)

    def __init__(self, numero, capacidade, status=MESA_DISPONIVEL):
        self.numero = numero
        self.capacidade = capacidade
        self.status = status


class Clientes(Base):
    __tablename__ = "clientes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_usuario = Column(Integer, ForeignKey("usuarios.id"), unique=True, nullable=False)
    contato = Column(String(20), nullable=False)

    usuario = relationship("Usuario", back_populates="cliente")
    reservas = relationship("Reserva", back_populates="cliente", cascade="all, delete-orphan")
    pedidos = relationship("Pedido", back_populates="cliente", cascade="all, delete-orphan")
    comandas = relationship("Comanda", back_populates="cliente")

    def __init__(self, id_usuario, contato):
        self.id_usuario = id_usuario
        self.contato = contato


class Reserva(Base):
    __tablename__ = "reservas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_cliente = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    id_mesa = Column(Integer, ForeignKey("mesas.id"), nullable=False)
    data_reserva = Column(DateTime, nullable=False)
    status = Column(Integer, default=RESERVA_ATIVA, nullable=False)

    cliente = relationship("Clientes", back_populates="reservas")
    mesa = relationship("Mesas")

    def __init__(self, id_cliente, id_mesa, data_reserva, status=RESERVA_ATIVA):
        self.id_cliente = id_cliente
        self.id_mesa = id_mesa
        self.data_reserva = data_reserva
        self.status = status


class Comanda(Base):
    """
    Comandas físicas do restaurante (ex.: 20 comandas numeradas de 1 a 20).
    Cada comanda fica LIVRE até um cliente "abrir" ela pra si; a partir daí
    os pedidos daquele atendimento ficam vinculados a essa comanda.
    """

    __tablename__ = "comandas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    numero = Column(Integer, unique=True, nullable=False)
    # 1 = livre / 0 = ocupada
    status = Column(Integer, default=COMANDA_LIVRE, nullable=False)
    id_cliente = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    aberta_em = Column(DateTime, nullable=True)

    cliente = relationship("Clientes", back_populates="comandas")
    pedidos = relationship("Pedido", back_populates="comanda", cascade="all, delete-orphan")

    def __init__(self, numero, status=COMANDA_LIVRE, id_cliente=None, aberta_em=None):
        self.numero = numero
        self.status = status
        self.id_cliente = id_cliente
        self.aberta_em = aberta_em


class Produto(Base):
    __tablename__ = "produtos"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    nome = Column("nome", String(100), nullable=False)
    descricao = Column("descricao", String(255), nullable=True)
    preco = Column(Numeric(10, 2), nullable=False)
    tipo = Column("tipo", Integer, default=PRATO, nullable=False)
    disponivel = Column("disponivel", Boolean, default=True, nullable=False)
    imagem_url = Column("imagem_url", String(500), nullable=True)

    def __init__(self, nome, preco, tipo=PRATO, descricao=None, disponivel=True, imagem_url=None):
        self.nome = nome
        self.preco = preco
        self.tipo = tipo
        self.descricao = descricao
        self.disponivel = disponivel
        self.imagem_url = imagem_url


class Pedido(Base):
    __tablename__ = "pedidos"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    id_comanda = Column("id_comanda", Integer, ForeignKey("comandas.id"), nullable=False)
    id_cliente = Column("id_cliente", Integer, ForeignKey("clientes.id"), nullable=False)
    total = Column(Numeric(10, 2), default=0, nullable=False)
    status = Column("status", Integer, default=PEDIDO_PENDENTE, nullable=False)
    data_pedido = Column("data_pedido", DateTime, nullable=False)

    comanda = relationship("Comanda", back_populates="pedidos")
    cliente = relationship("Clientes", back_populates="pedidos")
    itens = relationship("ItemPedido", cascade="all, delete-orphan")

    def __init__(self, id_comanda, id_cliente, total=0, status=PEDIDO_PENDENTE):
        self.id_comanda = id_comanda
        self.id_cliente = id_cliente
        self.total = total
        self.status = status
        self.data_pedido = datetime.now()

    def calcular_total(self):
        # percorre todos os itens do pedido e soma preco_unitario * quantidade
        self.total = sum(float(item.preco_unitario) * item.quantidade for item in self.itens)


class ItemPedido(Base):
    __tablename__ = "itens_pedido"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    id_pedido = Column("id_pedido", Integer, ForeignKey("pedidos.id"), nullable=False)
    id_produto = Column("id_produto", Integer, ForeignKey("produtos.id"), nullable=False)
    quantidade = Column("quantidade", Integer, nullable=False)
    preco_unitario = Column(Numeric(10, 2), nullable=False)
    observacao = Column("observacao", String(255), nullable=True)

    produto = relationship("Produto")

    def __init__(self, id_pedido, id_produto, quantidade, preco_unitario, observacao=None):
        self.id_pedido = id_pedido
        self.id_produto = id_produto
        self.quantidade = quantidade
        self.preco_unitario = preco_unitario
        self.observacao = observacao


class Restaurante(Base):
    __tablename__ = "restaurante"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    nome = Column("nome", String(100), nullable=False)
    endereco = Column("endereco", String(200), nullable=False)
    cnpj = Column("cnpj", String(14), unique=True, nullable=False)

    def __init__(self, nome, endereco, cnpj):
        self.nome = nome
        self.endereco = endereco
        self.cnpj = cnpj


# alembic revision --autogenerate -m "Initial Migration" - gera o arquivo de migração
# alembic upgrade head - aplica as mudanças no banco de dados
