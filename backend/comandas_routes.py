from datetime import datetime
from typing import List

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session

from constants import ADMIN, COMANDA_LIVRE, COMANDA_OCUPADA, FUNCIONARIO, PEDIDO_ANDAMENTO, PEDIDO_PENDENTE, RESERVA_ATIVA, RESERVA_CANCELADA
from dependencies import pegar_cliente, pegar_sessao, verificar_staff, verificar_token
from models import Clientes, Comanda, Pedido, Reserva, Usuario
from schemas import ComandaAbrirSchema, ComandaResponseSchema

comanda_router = APIRouter(prefix="/comandas", tags=["comandas"])


@comanda_router.get("/", response_model=List[ComandaResponseSchema])
async def listar_comandas(session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_staff)):
    """Lista todas as comandas e seus status (livre/ocupada). Funcionário ou admin."""
    return session.query(Comanda).all()


@comanda_router.get("/minha", response_model=ComandaResponseSchema)
async def minha_comanda(session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    """Retorna a comanda aberta no momento pelo cliente autenticado."""
    cliente = pegar_cliente(usuario, session)
    if not cliente:
        raise HTTPException(status_code=400, detail="Você ainda não é cliente. Faça uma reserva primeiro")

    comanda = (
        session.query(Comanda)
        .filter(Comanda.id_cliente == cliente.id, Comanda.status == COMANDA_OCUPADA)
        .first()
    )
    if not comanda:
        raise HTTPException(status_code=404, detail="Você não tem nenhuma comanda aberta no momento")
    return comanda


@comanda_router.post("/abrir", response_model=ComandaResponseSchema)
async def abrir_comanda(
    dados: ComandaAbrirSchema = Body(default_factory=ComandaAbrirSchema),
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """
    Abre a PRIMEIRA comanda livre disponível (menor número) e vincula ao
    cliente — o cliente não escolhe o número, o sistema atribui automaticamente.

    - Cliente comum: abre pra si mesmo (precisa já ser cliente formal, ou
      seja, já ter feito ao menos uma reserva).
    - Funcionário/admin: abre em nome de um cliente, informando 'id_cliente'
      no corpo da requisição.
    """
    if usuario.tipo in (FUNCIONARIO, ADMIN):
        if not dados.id_cliente:
            raise HTTPException(status_code=400, detail="Informe 'id_cliente' para abrir a comanda em nome dele")
        cliente = session.query(Clientes).filter(Clientes.id == dados.id_cliente).first()
        if not cliente:
            raise HTTPException(status_code=404, detail="Cliente não encontrado")
    else:
        cliente = pegar_cliente(usuario, session)
        if not cliente:
            raise HTTPException(status_code=400, detail="Você ainda não é cliente. Faça uma reserva primeiro")

    comanda_ja_aberta = (
        session.query(Comanda).filter(Comanda.id_cliente == cliente.id, Comanda.status == COMANDA_OCUPADA).first()
    )
    if comanda_ja_aberta:
        raise HTTPException(
            status_code=400, detail=f"Esse cliente já está com a comanda {comanda_ja_aberta.numero} aberta"
        )

    comanda = session.query(Comanda).filter(Comanda.status == COMANDA_LIVRE).order_by(Comanda.numero).first()
    if not comanda:
        raise HTTPException(status_code=400, detail="Não há comandas livres no momento")

    comanda.status = COMANDA_OCUPADA
    comanda.id_cliente = cliente.id
    comanda.aberta_em = datetime.now()
    session.commit()
    session.refresh(comanda)
    return comanda


@comanda_router.post("/{numero_comanda}/fechar")
async def fechar_comanda(
    numero_comanda: int,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_staff),
):
    """
    Libera uma comanda (volta a ficar livre para o próximo cliente).
    Só pode ser fechada se não houver pedidos pendentes/em andamento nela.
    Funcionário ou admin.
    """
    comanda = session.query(Comanda).filter(Comanda.numero == numero_comanda).first()
    if not comanda:
        raise HTTPException(status_code=404, detail="Comanda não encontrada")
    if comanda.status != COMANDA_OCUPADA:
        raise HTTPException(status_code=400, detail="Essa comanda já está livre")

    pedidos_em_aberto = (
        session.query(Pedido)
        .filter(Pedido.id_comanda == comanda.id, Pedido.status.in_([PEDIDO_PENDENTE, PEDIDO_ANDAMENTO]))
        .count()
    )
    if pedidos_em_aberto:
        raise HTTPException(
            status_code=400,
            detail="Existem pedidos pendentes/em andamento nessa comanda. Conclua ou cancele antes de fechar",
        )

    # Libera a(s) reserva(s) que trouxeram esse cliente até aqui: qualquer
    # reserva ATIVA dele cujo horário já chegou (reservas para outro dia no
    # futuro não são mexidas).
    reservas_a_liberar = (
        session.query(Reserva)
        .filter(
            Reserva.id_cliente == comanda.id_cliente,
            Reserva.status == RESERVA_ATIVA,
            Reserva.data_reserva <= datetime.now(),
        )
        .all()
    )
    for reserva in reservas_a_liberar:
        reserva.status = RESERVA_CANCELADA

    comanda.status = COMANDA_LIVRE
    comanda.id_cliente = None
    comanda.aberta_em = None
    session.commit()
    return {"mensagem": f"Comanda {numero_comanda} liberada com sucesso"}


@comanda_router.get("/{numero_comanda}/extrato")
async def extrato_comanda(
    numero_comanda: int,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """
    Mostra todos os pedidos feitos na comanda e o total consumido.
    Não existe pagamento no sistema — isso é só um resumo do consumo.
    Dono da comanda, funcionário ou admin podem ver.
    """
    comanda = session.query(Comanda).filter(Comanda.numero == numero_comanda).first()
    if not comanda:
        raise HTTPException(status_code=404, detail="Comanda não encontrada")

    cliente = pegar_cliente(usuario, session)
    eh_dono = cliente is not None and comanda.id_cliente == cliente.id
    if not eh_dono and usuario.tipo not in (FUNCIONARIO, ADMIN):
        raise HTTPException(status_code=403, detail="Você não tem autorização para ver essa comanda")

    pedidos = session.query(Pedido).filter(Pedido.id_comanda == comanda.id).all()
    total = sum(float(p.total) for p in pedidos)
    return {
        "comanda": numero_comanda,
        "status": comanda.status,
        "total_consumido": round(total, 2),
        "quantidade_pedidos": len(pedidos),
        "pedidos": pedidos,
    }
