from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import relationship

from constants import ATIVO, CLIENTE, COMANDA_LIVRE, COMANDA_OCUPADA, MESA_DISPONIVEL, PEDIDO_PENDENTE, PRATO, RESERVA_ATIVA
from database import Base

# Os modelos usam o construtor padrão do SQLAlchemy: Usuario(nome=..., email=...).
# Valores omitidos assumem o default de cada coluna.
#
# alembic revision --autogenerate -m "mensagem"   -> gera a migração
# alembic upgrade head                            -> aplica no banco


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

    cliente = relationship("Clientes", back_populates="usuario", uselist=False, cascade="all, delete-orphan")


class Mesas(Base):
    __tablename__ = "mesas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    numero = Column(Integer, unique=True, nullable=False)
    capacidade = Column(Integer, nullable=False)
    # 1 = disponível / 0 = reservada (a disponibilidade real por horário é calculada, ver dependencies.py)
    status = Column(Integer, default=MESA_DISPONIVEL, nullable=False)


class Clientes(Base):
    __tablename__ = "clientes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_usuario = Column(Integer, ForeignKey("usuarios.id"), unique=True, nullable=False)
    contato = Column(String(20), nullable=False)

    usuario = relationship("Usuario", back_populates="cliente")
    reservas = relationship("Reserva", back_populates="cliente", cascade="all, delete-orphan")
    pedidos = relationship("Pedido", back_populates="cliente", cascade="all, delete-orphan")
    comandas = relationship("Comanda", back_populates="cliente")


class Reserva(Base):
    __tablename__ = "reservas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_cliente = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    id_mesa = Column(Integer, ForeignKey("mesas.id"), nullable=False)
    data_reserva = Column(DateTime, nullable=False)
    status = Column(Integer, default=RESERVA_ATIVA, nullable=False)

    cliente = relationship("Clientes", back_populates="reservas")
    mesa = relationship("Mesas")


class Comanda(Base):
    """
    Comandas físicas do restaurante (numeradas de 1 a TOTAL_COMANDAS).
    Ficam LIVRES até serem abertas para um cliente; os pedidos do atendimento
    ficam vinculados a elas.
    """

    __tablename__ = "comandas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    numero = Column(Integer, unique=True, nullable=False)
    status = Column(Integer, default=COMANDA_LIVRE, nullable=False)  # 1 = livre / 0 = ocupada
    id_cliente = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    aberta_em = Column(DateTime, nullable=True)

    cliente = relationship("Clientes", back_populates="comandas")
    pedidos = relationship("Pedido", back_populates="comanda", cascade="all, delete-orphan")

    def ocupar(self, id_cliente: int) -> None:
        self.status = COMANDA_OCUPADA
        self.id_cliente = id_cliente
        self.aberta_em = datetime.now()

    def liberar(self) -> None:
        self.status = COMANDA_LIVRE
        self.id_cliente = None
        self.aberta_em = None


class Produto(Base):
    __tablename__ = "produtos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nome = Column(String(100), nullable=False)
    descricao = Column(String(255), nullable=True)
    preco = Column(Numeric(10, 2), nullable=False)
    tipo = Column(Integer, default=PRATO, nullable=False)
    disponivel = Column(Boolean, default=True, nullable=False)
    imagem_url = Column(String(500), nullable=True)


class Pedido(Base):
    __tablename__ = "pedidos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_comanda = Column(Integer, ForeignKey("comandas.id"), nullable=False)
    id_cliente = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    total = Column(Numeric(10, 2), default=0, nullable=False)
    status = Column(Integer, default=PEDIDO_PENDENTE, nullable=False)
    data_pedido = Column(DateTime, default=datetime.now, nullable=False)

    comanda = relationship("Comanda", back_populates="pedidos")
    cliente = relationship("Clientes", back_populates="pedidos")
    itens = relationship("ItemPedido", cascade="all, delete-orphan")

    def calcular_total(self) -> None:
        self.total = sum(float(item.preco_unitario) * item.quantidade for item in self.itens)


class ItemPedido(Base):
    __tablename__ = "itens_pedido"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_pedido = Column(Integer, ForeignKey("pedidos.id"), nullable=False)
    id_produto = Column(Integer, ForeignKey("produtos.id"), nullable=False)
    quantidade = Column(Integer, nullable=False)
    preco_unitario = Column(Numeric(10, 2), nullable=False)
    observacao = Column(String(255), nullable=True)

    produto = relationship("Produto")
