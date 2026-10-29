from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from constants import PEDIDO_ANDAMENTO, PEDIDO_CANCELADO, PEDIDO_CONCLUIDO, PEDIDO_PENDENTE, COMANDA_OCUPADA
from database import pegar_sessao
from dependencies import (
    buscar_ou_404,
    consulta_do_usuario,
    eh_dono_ou_staff,
    eh_staff,
    exigir_cliente,
    verificar_admin,
    verificar_staff,
    verificar_token,
)
from models import Comanda, ItemPedido, Pedido, Produto, Usuario
from schemas import ItemPedidoSchema, PedidoResponseSchema, PedidoSchema

# Todas as rotas de pedidos exigem login (verificar_token roda uma vez por requisição)
order_router = APIRouter(prefix="/pedidos", tags=["pedidos"], dependencies=[Depends(verificar_token)])


def _buscar_pedido(session: Session, id_pedido: int, usuario: Usuario, acao: str) -> Pedido:
    """Pedido existente que o usuário pode mexer (dono, funcionário ou admin)."""
    pedido = buscar_ou_404(session, Pedido, id_pedido, "Pedido não encontrado")
    if not eh_dono_ou_staff(usuario, pedido.id_cliente, session):
        raise HTTPException(status_code=403, detail=f"Você não tem autorização para {acao} esse pedido")
    return pedido


def _exigir_pendente(pedido: Pedido) -> None:
    if pedido.status != PEDIDO_PENDENTE:
        raise HTTPException(status_code=400, detail="Esse pedido não está mais pendente e não pode ser alterado")


def _salvar(session: Session, pedido: Pedido) -> Pedido:
    session.commit()
    session.refresh(pedido)
    return pedido


def _comanda_do_pedido(session: Session, dados: PedidoSchema, usuario: Usuario) -> Comanda:
    """Descobre em qual comanda o pedido será lançado, conforme quem pede."""
    if eh_staff(usuario):
        if not dados.numero_comanda:
            raise HTTPException(status_code=400, detail="Informe 'numero_comanda' para lançar o pedido")
        comanda = session.query(Comanda).filter(Comanda.numero == dados.numero_comanda).first()
        if not comanda:
            raise HTTPException(status_code=404, detail="Comanda não encontrada")
        return comanda

    cliente = exigir_cliente(usuario, session)
    if dados.numero_comanda:
        comanda = session.query(Comanda).filter(Comanda.numero == dados.numero_comanda).first()
        if not comanda:
            raise HTTPException(status_code=404, detail="Comanda não encontrada")
        if comanda.id_cliente != cliente.id:
            raise HTTPException(status_code=403, detail="Essa comanda não pertence a você")
        return comanda

    comanda = (
        session.query(Comanda).filter(Comanda.id_cliente == cliente.id, Comanda.status == COMANDA_OCUPADA).first()
    )
    if not comanda:
        raise HTTPException(status_code=400, detail="Você não tem nenhuma comanda aberta. Abra uma comanda antes de pedir")
    return comanda


@order_router.post("/", response_model=PedidoResponseSchema)
def criar_pedido(
    dados: PedidoSchema,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """
    Cria um pedido numa comanda já aberta (ver POST /comandas/abrir).
    Cliente: usa a comanda aberta dele (o número é opcional). Funcionário/admin:
    precisa informar 'numero_comanda'.
    """
    comanda = _comanda_do_pedido(session, dados, usuario)
    if comanda.status != COMANDA_OCUPADA or not comanda.id_cliente:
        raise HTTPException(status_code=400, detail="Essa comanda ainda não foi aberta para nenhum cliente")

    pedido = Pedido(id_comanda=comanda.id, id_cliente=comanda.id_cliente)
    session.add(pedido)
    return _salvar(session, pedido)


@order_router.get("/listar", response_model=List[PedidoResponseSchema])
def listar_pedidos(session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    """Equipe vê todos os pedidos; cliente vê só os próprios."""
    return consulta_do_usuario(session, Pedido, usuario).all()


@order_router.get("/{id_pedido}", response_model=PedidoResponseSchema)
def visualizar_pedido(id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    return _buscar_pedido(session, id_pedido, usuario, "ver")


@order_router.post("/{id_pedido}/itens", response_model=PedidoResponseSchema)
def adicionar_item(
    id_pedido: int,
    dados: ItemPedidoSchema,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """Adiciona um item do cardápio ao pedido e recalcula o total."""
    pedido = _buscar_pedido(session, id_pedido, usuario, "alterar")
    _exigir_pendente(pedido)

    produto = buscar_ou_404(session, Produto, dados.id_produto, "Produto não encontrado")
    if not produto.disponivel:
        raise HTTPException(status_code=400, detail="Esse produto não está disponível no momento")

    session.add(
        ItemPedido(
            id_pedido=pedido.id,
            id_produto=produto.id,
            quantidade=dados.quantidade,
            preco_unitario=float(produto.preco),
            observacao=dados.observacao,
        )
    )
    session.flush()
    session.refresh(pedido)  # recarrega a lista de itens, já com o novo
    pedido.calcular_total()
    return _salvar(session, pedido)


@order_router.delete("/itens/{id_item}", response_model=PedidoResponseSchema)
def remover_item(id_item: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    """Remove um item (só enquanto o pedido está pendente)."""
    item = buscar_ou_404(session, ItemPedido, id_item, "Item não encontrado")
    pedido = _buscar_pedido(session, item.id_pedido, usuario, "alterar")
    _exigir_pendente(pedido)

    session.delete(item)
    session.flush()
    session.refresh(pedido)
    pedido.calcular_total()
    return _salvar(session, pedido)


@order_router.post("/{id_pedido}/andamento", response_model=PedidoResponseSchema)
def marcar_andamento(id_pedido: int, session: Session = Depends(pegar_sessao), _: Usuario = Depends(verificar_staff)):
    """Pedido pendente -> em preparo. Funcionário ou admin."""
    pedido = buscar_ou_404(session, Pedido, id_pedido, "Pedido não encontrado")
    _exigir_pendente(pedido)
    if not pedido.itens:
        raise HTTPException(status_code=400, detail="Adicione itens ao pedido antes de iniciar o preparo")

    pedido.status = PEDIDO_ANDAMENTO
    return _salvar(session, pedido)


@order_router.post("/{id_pedido}/concluir", response_model=PedidoResponseSchema)
def concluir_pedido(id_pedido: int, session: Session = Depends(pegar_sessao), _: Usuario = Depends(verificar_staff)):
    """Pedido em preparo -> concluído/entregue. Funcionário ou admin."""
    pedido = buscar_ou_404(session, Pedido, id_pedido, "Pedido não encontrado")
    if pedido.status != PEDIDO_ANDAMENTO:
        raise HTTPException(status_code=400, detail="Só é possível concluir um pedido que está em preparo")

    pedido.status = PEDIDO_CONCLUIDO
    return _salvar(session, pedido)


@order_router.post("/{id_pedido}/cancelar", response_model=PedidoResponseSchema)
def cancelar_pedido(id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    """Cancela (sem deletar) um pedido pendente ou em preparo. Dono, funcionário ou admin."""
    pedido = _buscar_pedido(session, id_pedido, usuario, "cancelar")
    if pedido.status not in (PEDIDO_PENDENTE, PEDIDO_ANDAMENTO):
        raise HTTPException(status_code=400, detail="Esse pedido já foi concluído ou cancelado")

    pedido.status = PEDIDO_CANCELADO
    return _salvar(session, pedido)


@order_router.delete("/{id_pedido}")
def deletar_pedido(id_pedido: int, session: Session = Depends(pegar_sessao), _: Usuario = Depends(verificar_admin)):
    """Exclui o pedido definitivamente. Regra do restaurante: só o admin (funcionário não)."""
    session.delete(buscar_ou_404(session, Pedido, id_pedido, "Pedido não encontrado"))
    session.commit()
    return {"mensagem": f"Pedido {id_pedido} deletado com sucesso"}
