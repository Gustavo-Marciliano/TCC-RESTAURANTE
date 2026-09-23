from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Usuário / Autenticação
# ---------------------------------------------------------------------------
class UsuarioSchema(BaseModel):
    """Usado no cadastro público. Todo cadastro público entra como CLIENTE."""

    nome: str
    email: str
    senha: str
    ativo: Optional[int] = 1

    class Config:
        from_attributes = True

class ClienteDetalheSchema(BaseModel):
    nome: str
    email: str
    contato: Optional[str] = None
    tipo: int

    class Config:
        from_attributes = True

class UsuarioStaffSchema(BaseModel):
    """Usado pelo admin para criar contas de funcionário ou administrador."""

    nome: str
    email: str
    senha: str
    tipo: int  # 1 = funcionário, 2 = admin
    ativo: Optional[int] = 1

    class Config:
        from_attributes = True


class UsuarioResponseSchema(BaseModel):
    id: int
    nome: str
    email: str
    ativo: int
    tipo: int

    class Config:
        from_attributes = True


class LoginSchema(BaseModel):
    email: str
    senha: str

    class Config:
        from_attributes = True

class SolicitarResetSchema(BaseModel):
    email: str

    class Config:
        from_attributes = True


class RedefinirSenhaSchema(BaseModel):
    email: str
    codigo: str
    nova_senha: str

    class Config:
        from_attributes = True
# ---------------------------------------------------------------------------
# Mesas / Reservas
# ---------------------------------------------------------------------------
class MesaSchema(BaseModel):
    numero: int
    capacidade: int

    class Config:
        from_attributes = True


class MesaResponseSchema(BaseModel):
    id: int
    numero: int
    capacidade: int
    status: int

    class Config:
        from_attributes = True


class ReservaSchema(BaseModel):
    id_mesa: int
    data_reserva: datetime
    # Só é obrigatório na primeira reserva do usuário (quando ele ainda não é
    # cliente formal). Nas próximas reservas o contato já salvo é reaproveitado.
    contato: Optional[str] = None

    class Config:
        from_attributes = True


class ReservaResponseSchema(BaseModel):
    id: int
    id_cliente: int
    id_mesa: int
    data_reserva: datetime
    status: int

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Produtos (cardápio)
# ---------------------------------------------------------------------------
class ProdutoSchema(BaseModel):
    nome: str
    preco: float
    tipo: int
    descricao: Optional[str] = None
    disponivel: Optional[bool] = True
    imagem_url: Optional[str] = None

    class Config:
        from_attributes = True


class ProdutoResponseSchema(BaseModel):
    id: int
    nome: str
    preco: float
    tipo: int
    descricao: Optional[str] = None
    disponivel: bool
    imagem_url: Optional[str] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Comandas
# ---------------------------------------------------------------------------
class ComandaAbrirSchema(BaseModel):
    # Só é usado quando quem chama a rota é funcionário/admin, para abrir a
    # comanda em nome de um cliente específico.
    id_cliente: Optional[int] = None

    class Config:
        from_attributes = True


class ComandaResponseSchema(BaseModel):
    id: int
    numero: int
    status: int
    id_cliente: Optional[int] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Pedidos
# ---------------------------------------------------------------------------
class PedidoSchema(BaseModel):
    # Opcional para o cliente comum: se não informado, o sistema usa a
    # comanda que ele já tem aberta. Funcionário/admin precisam informar,
    # já que estão lançando o pedido em nome de outra pessoa.
    numero_comanda: Optional[int] = None

    class Config:
        from_attributes = True


class ItemPedidoSchema(BaseModel):
    id_produto: int
    quantidade: int
    observacao: Optional[str] = None

    class Config:
        from_attributes = True


class ItemPedidoResponseSchema(BaseModel):
    id: int
    id_produto: int
    quantidade: int
    preco_unitario: float
    observacao: Optional[str] = None

    class Config:
        from_attributes = True


class PedidoResponseSchema(BaseModel):
    id: int
    id_comanda: int
    id_cliente: int
    status: int
    total: float
    itens: List[ItemPedidoResponseSchema] = []

    class Config:
        from_attributes = True
