from datetime import datetime
from typing import List

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session

from constants import (
    COMANDA_LIVRE,
    COMANDA_OCUPADA,
    PEDIDO_ANDAMENTO,
    PEDIDO_CANCELADO,
    PEDIDO_PENDENTE,
    RESERVA_ATIVA,
    RESERVA_CANCELADA,
)
from database import pegar_sessao
from dependencies import buscar_ou_404, eh_dono_ou_staff, eh_staff, exigir_cliente, verificar_staff, verificar_token
from models import Clientes, Comanda, Pedido, Reserva, Usuario
from schemas import ComandaAbrirSchema, ComandaResponseSchema, ExtratoComandaSchema, PedidoResponseSchema

comanda_router = APIRouter(prefix="/comandas", tags=["comandas"])


def _comanda_aberta_do_cliente(session: Session, id_cliente: int):
    return session.query(Comanda).filter(Comanda.id_cliente == id_cliente, Comanda.status == COMANDA_OCUPADA).first()


def _comanda_por_numero(session: Session, numero: int) -> Comanda:
    comanda = session.query(Comanda).filter(Comanda.numero == numero).first()
    if not comanda:
        raise HTTPException(status_code=404, detail="Comanda não encontrada")
    return comanda


@comanda_router.get("/", response_model=List[ComandaResponseSchema])
def listar_comandas(session: Session = Depends(pegar_sessao), _: Usuario = Depends(verificar_staff)):
    """Todas as comandas e seus status. Funcionário ou admin."""
    return session.query(Comanda).all()


@comanda_router.get("/minha", response_model=ComandaResponseSchema)
def minha_comanda(session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    """Comanda aberta no momento pelo cliente autenticado."""
    cliente = exigir_cliente(usuario, session)
    comanda = _comanda_aberta_do_cliente(session, cliente.id)
    if not comanda:
        raise HTTPException(status_code=404, detail="Você não tem nenhuma comanda aberta no momento")
    return comanda


@comanda_router.post("/abrir", response_model=ComandaResponseSchema)
def abrir_comanda(
    dados: ComandaAbrirSchema = Body(default_factory=ComandaAbrirSchema),
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """
    Abre a primeira comanda livre (menor número) para um cliente; ele não
    escolhe o número. Cliente comum abre para si (precisa ter feito ao menos
    uma reserva); funcionário/admin informa 'id_cliente' no corpo.
    """
    if eh_staff(usuario):
        if not dados.id_cliente:
            raise HTTPException(status_code=400, detail="Informe 'id_cliente' para abrir a comanda em nome dele")
        cliente = buscar_ou_404(session, Clientes, dados.id_cliente, "Cliente não encontrado")
    else:
        cliente = exigir_cliente(usuario, session)

    ja_aberta = _comanda_aberta_do_cliente(session, cliente.id)
    if ja_aberta:
        raise HTTPException(status_code=400, detail=f"Esse cliente já está com a comanda {ja_aberta.numero} aberta")

    comanda = session.query(Comanda).filter(Comanda.status == COMANDA_LIVRE).order_by(Comanda.numero).first()
    if not comanda:
        raise HTTPException(status_code=400, detail="Não há comandas livres no momento")

    comanda.ocupar(cliente.id)
    session.commit()
    session.refresh(comanda)
    return comanda


@comanda_router.post("/{numero_comanda}/fechar")
def fechar_comanda(
    numero_comanda: int,
    session: Session = Depends(pegar_sessao),
    _: Usuario = Depends(verificar_staff),
):
    """
    Libera a comanda para o próximo cliente. Só fecha se não houver pedidos
    pendentes/em andamento. Funcionário ou admin.
    """
    comanda = _comanda_por_numero(session, numero_comanda)
    if comanda.status != COMANDA_OCUPADA:
        raise HTTPException(status_code=400, detail="Essa comanda já está livre")

    em_aberto = (
        session.query(Pedido)
        .filter(Pedido.id_comanda == comanda.id, Pedido.status.in_([PEDIDO_PENDENTE, PEDIDO_ANDAMENTO]))
        .count()
    )
    if em_aberto:
        raise HTTPException(
            status_code=400,
            detail="Existem pedidos pendentes/em andamento nessa comanda. Conclua ou cancele antes de fechar",
        )

    # Baixa nas reservas ATIVAS do cliente cujo horário já chegou (futuras ficam)
    reservas = session.query(Reserva).filter(
        Reserva.id_cliente == comanda.id_cliente,
        Reserva.status == RESERVA_ATIVA,
        Reserva.data_reserva <= datetime.now(),
    )
    for reserva in reservas:
        reserva.status = RESERVA_CANCELADA

    comanda.liberar()
    session.commit()
    return {"mensagem": f"Comanda {numero_comanda} liberada com sucesso"}


@comanda_router.get("/{numero_comanda}/extrato", response_model=ExtratoComandaSchema)
def extrato_comanda(
    numero_comanda: int,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """
    Pedidos da comanda e total consumido (pedidos cancelados não entram na
    soma). Não há pagamento no sistema: é só um resumo. Dono, funcionário ou admin.
    """
    comanda = _comanda_por_numero(session, numero_comanda)
    if not eh_dono_ou_staff(usuario, comanda.id_cliente, session):
        raise HTTPException(status_code=403, detail="Você não tem autorização para ver essa comanda")

    pedidos = session.query(Pedido).filter(Pedido.id_comanda == comanda.id).all()
    total = sum(float(p.total) for p in pedidos if p.status != PEDIDO_CANCELADO)
    return ExtratoComandaSchema(
        comanda=numero_comanda,
        status=comanda.status,
        total_consumido=round(total, 2),
        quantidade_pedidos=len(pedidos),
        pedidos=[PedidoResponseSchema.model_validate(p) for p in pedidos],
    )
