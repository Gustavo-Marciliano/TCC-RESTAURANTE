from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class Resposta(BaseModel):
    """Base dos schemas de resposta: permite devolver objetos do SQLAlchemy direto."""

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Usuário / Autenticação
# ---------------------------------------------------------------------------
class UsuarioSchema(BaseModel):
    """Cadastro público. Todo cadastro público entra como CLIENTE."""

    nome: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=100)
    senha: str = Field(min_length=6, max_length=72)  # 72 = limite do bcrypt


class UsuarioStaffSchema(UsuarioSchema):
    """Usado pelo admin para criar funcionário (1) ou administrador (2)."""

    tipo: int
    ativo: int = 1


class UsuarioResponseSchema(Resposta):
    id: int
    nome: str
    email: str
    ativo: int
    tipo: int


class ClienteDetalheSchema(Resposta):
    nome: str
    email: str
    contato: Optional[str] = None
    tipo: int


class LoginSchema(BaseModel):
    email: str
    senha: str


class SolicitarResetSchema(BaseModel):
    email: str


class RedefinirSenhaSchema(BaseModel):
    email: str
    codigo: str
    nova_senha: str = Field(min_length=6, max_length=72)


# ---------------------------------------------------------------------------
# Mesas / Reservas
# ---------------------------------------------------------------------------
class MesaSchema(BaseModel):
    numero: int = Field(gt=0)
    capacidade: int = Field(gt=0)


class MesaResponseSchema(Resposta):
    id: int
    numero: int
    capacidade: int
    status: int


class ReservaSchema(BaseModel):
    id_mesa: int
    data_reserva: datetime
    # Obrigatório só na primeira reserva (quando o usuário ainda não é cliente)
    contato: Optional[str] = Field(default=None, max_length=20)


class ReservaResponseSchema(Resposta):
    id: int
    id_cliente: int
    id_mesa: int
    data_reserva: datetime
    status: int


# ---------------------------------------------------------------------------
# Produtos (cardápio)
# ---------------------------------------------------------------------------
class ProdutoSchema(BaseModel):
    nome: str = Field(min_length=1, max_length=100)
    preco: float = Field(ge=0)
    tipo: int
    descricao: Optional[str] = Field(default=None, max_length=255)
    disponivel: Optional[bool] = True
    imagem_url: Optional[str] = Field(default=None, max_length=500)


class ProdutoResponseSchema(Resposta):
    id: int
    nome: str
    preco: float
    tipo: int
    descricao: Optional[str] = None
    disponivel: bool
    imagem_url: Optional[str] = None


# ---------------------------------------------------------------------------
# Comandas
# ---------------------------------------------------------------------------
class ComandaAbrirSchema(BaseModel):
    # Só usado por funcionário/admin, para abrir a comanda em nome de um cliente
    id_cliente: Optional[int] = None


class ComandaResponseSchema(Resposta):
    id: int
    numero: int
    status: int
    id_cliente: Optional[int] = None


# ---------------------------------------------------------------------------
# Pedidos
# ---------------------------------------------------------------------------
class PedidoSchema(BaseModel):
    # Opcional para o cliente (usa a comanda aberta dele); obrigatório para a equipe
    numero_comanda: Optional[int] = None


class ItemPedidoSchema(BaseModel):
    id_produto: int
    quantidade: int = Field(gt=0, le=99)
    observacao: Optional[str] = Field(default=None, max_length=255)


class ItemPedidoResponseSchema(Resposta):
    id: int
    id_produto: int
    quantidade: int
    preco_unitario: float
    observacao: Optional[str] = None


class PedidoResponseSchema(Resposta):
    id: int
    id_comanda: int
    id_cliente: int
    status: int
    total: float
    itens: List[ItemPedidoResponseSchema] = []


class ExtratoComandaSchema(Resposta):
    comanda: int
    status: int
    total_consumido: float
    quantidade_pedidos: int
    pedidos: List[PedidoResponseSchema]
