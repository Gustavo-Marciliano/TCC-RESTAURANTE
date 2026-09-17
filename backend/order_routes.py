from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from constants import (
    ADMIN,
    COMANDA_OCUPADA,
    FUNCIONARIO,
    PEDIDO_ANDAMENTO,
    PEDIDO_CANCELADO,
    PEDIDO_CONCLUIDO,
    PEDIDO_PENDENTE,
)
from dependencies import pegar_cliente, pegar_sessao, verificar_admin, verificar_staff, verificar_token
from models import Clientes, Comanda, ItemPedido, Pedido, Produto, Usuario
from schemas import ItemPedidoSchema, PedidoResponseSchema, PedidoSchema

# Todas as rotas de pedidos exigem autenticação (igual na pizzaria)
order_router = APIRouter(prefix="/pedidos", tags=["pedidos"], dependencies=[Depends(verificar_token)])


def _pode_ver_ou_editar(usuario: Usuario, pedido: Pedido, session: Session) -> bool:
    """Dono do pedido, funcionário ou admin podem ver/alterar."""
    if usuario.tipo in (FUNCIONARIO, ADMIN):
        return True
    cliente = pegar_cliente(usuario, session)
    return cliente is not None and cliente.id == pedido.id_cliente


@order_router.get("/")
async def home():
    """Rota padrão de pedidos do sistema. Todas as rotas de pedidos precisam de autenticação."""
    return {"mensagem": "Você acessou a rota de pedidos!"}


@order_router.post("/", response_model=PedidoResponseSchema)
async def criar_pedido(
    pedido_schema: PedidoSchema,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """
    Cria um novo pedido dentro de uma comanda já aberta (ver POST /comandas/abrir).

    - Cliente: não precisa informar 'numero_comanda' — o sistema usa
      automaticamente a comanda que ele já tem aberta. Se quiser, ele ainda
      pode informar o número, desde que seja o da própria comanda.
    - Funcionário/admin: precisa informar 'numero_comanda', já que está
      lançando o pedido em nome de outra pessoa.
    """
    if usuario.tipo in (FUNCIONARIO, ADMIN):
        if not pedido_schema.numero_comanda:
            raise HTTPException(status_code=400, detail="Informe 'numero_comanda' para lançar o pedido")
        comanda = session.query(Comanda).filter(Comanda.numero == pedido_schema.numero_comanda).first()
        if not comanda:
            raise HTTPException(status_code=404, detail="Comanda não encontrada")
    else:
        cliente = pegar_cliente(usuario, session)
        if not cliente:
            raise HTTPException(status_code=400, detail="Você ainda não é cliente. Faça uma reserva primeiro")

        if pedido_schema.numero_comanda:
            comanda = session.query(Comanda).filter(Comanda.numero == pedido_schema.numero_comanda).first()
            if not comanda:
                raise HTTPException(status_code=404, detail="Comanda não encontrada")
            if comanda.id_cliente != cliente.id:
                raise HTTPException(status_code=403, detail="Essa comanda não pertence a você")
        else:
            comanda = (
                session.query(Comanda)
                .filter(Comanda.id_cliente == cliente.id, Comanda.status == COMANDA_OCUPADA)
                .first()
            )
            if not comanda:
                raise HTTPException(
                    status_code=400, detail="Você não tem nenhuma comanda aberta. Abra uma comanda antes de pedir"
                )

    if comanda.status != COMANDA_OCUPADA or not comanda.id_cliente:
        raise HTTPException(status_code=400, detail="Essa comanda ainda não foi aberta para nenhum cliente")

    novo_pedido = Pedido(id_comanda=comanda.id, id_cliente=comanda.id_cliente, total=0, status=PEDIDO_PENDENTE)
    session.add(novo_pedido)
    session.commit()
    session.refresh(novo_pedido)
    return novo_pedido


@order_router.get("/listar", response_model=List[PedidoResponseSchema])
async def listar_pedidos(session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    """Funcionário/admin veem todos os pedidos. Cliente vê somente os próprios."""
    if usuario.tipo in (FUNCIONARIO, ADMIN):
        return session.query(Pedido).all()

    cliente = pegar_cliente(usuario, session)
    if not cliente:
        return []
    return session.query(Pedido).filter(Pedido.id_cliente == cliente.id).all()


@order_router.get("/{id_pedido}", response_model=PedidoResponseSchema)
async def visualizar_pedido(
    id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)
):
    pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido não encontrado")
    if not _pode_ver_ou_editar(usuario, pedido, session):
        raise HTTPException(status_code=403, detail="Você não tem autorização para ver esse pedido")
    return pedido


@order_router.post("/{id_pedido}/itens", response_model=PedidoResponseSchema)
async def adicionar_item(
    id_pedido: int,
    item_schema: ItemPedidoSchema,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """Adiciona um item do cardápio ao pedido (recalcula o total automaticamente)."""
    pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido não encontrado")
    if not _pode_ver_ou_editar(usuario, pedido, session):
        raise HTTPException(status_code=403, detail="Você não tem autorização para alterar esse pedido")
    if pedido.status != PEDIDO_PENDENTE:
        raise HTTPException(status_code=400, detail="Esse pedido não está mais pendente e não pode ser alterado")

    produto = session.query(Produto).filter(Produto.id == item_schema.id_produto).first()
    if not produto:
        raise HTTPException(status_code=404, detail="Produto não encontrado")
    if not produto.disponivel:
        raise HTTPException(status_code=400, detail="Esse produto não está disponível no momento")

    item = ItemPedido(
        id_pedido=pedido.id,
        id_produto=produto.id,
        quantidade=item_schema.quantidade,
        preco_unitario=float(produto.preco),
        observacao=item_schema.observacao,
    )
    session.add(item)
    session.flush()
    pedido.calcular_total()
    session.commit()
    session.refresh(pedido)
    return pedido


@order_router.delete("/itens/{id_item}", response_model=PedidoResponseSchema)
async def remover_item(
    id_item: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)
):
    """Remove um item do pedido (só permitido enquanto o pedido está pendente)."""
    item = session.query(ItemPedido).filter(ItemPedido.id == id_item).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item não encontrado")

    pedido = session.query(Pedido).filter(Pedido.id == item.id_pedido).first()
    if not _pode_ver_ou_editar(usuario, pedido, session):
        raise HTTPException(status_code=403, detail="Você não tem autorização para alterar esse pedido")
    if pedido.status != PEDIDO_PENDENTE:
        raise HTTPException(status_code=400, detail="Esse pedido não está mais pendente e não pode ser alterado")

    session.delete(item)
    session.flush()
    pedido.calcular_total()
    session.commit()
    session.refresh(pedido)
    return pedido


@order_router.post("/{id_pedido}/andamento", response_model=PedidoResponseSchema)
async def marcar_andamento(
    id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_staff)
):
    """Marca o pedido como em preparo/andamento. Funcionário ou admin."""
    pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido não encontrado")

    pedido.status = PEDIDO_ANDAMENTO
    session.commit()
    session.refresh(pedido)
    return pedido


@order_router.post("/{id_pedido}/concluir", response_model=PedidoResponseSchema)
async def concluir_pedido(
    id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_staff)
):
    """Marca o pedido como concluído/entregue. Funcionário ou admin."""
    pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido não encontrado")

    pedido.status = PEDIDO_CONCLUIDO
    session.commit()
    session.refresh(pedido)
    return pedido


@order_router.post("/{id_pedido}/cancelar", response_model=PedidoResponseSchema)
async def cancelar_pedido(
    id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)
):
    """Cancela um pedido (não deleta). Dono do pedido, funcionário ou admin."""
    pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido não encontrado")
    if not _pode_ver_ou_editar(usuario, pedido, session):
        raise HTTPException(status_code=403, detail="Você não tem autorização para cancelar esse pedido")

    pedido.status = PEDIDO_CANCELADO
    session.commit()
    session.refresh(pedido)
    return pedido


@order_router.delete("/{id_pedido}")
async def deletar_pedido(
    id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_admin)
):
    """
    Exclui um pedido definitivamente do banco de dados.

    Regra do restaurante: um funcionário NÃO pode deletar pedidos — essa ação
    é exclusiva do admin (por isso a dependência é verificar_admin, e não
    verificar_staff).
    """
    pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido não encontrado")

    session.delete(pedido)
    session.commit()
    return {"mensagem": f"Pedido {id_pedido} deletado com sucesso"}
