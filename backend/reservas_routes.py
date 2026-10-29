from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from constants import RESERVA_CANCELADA
from database import pegar_sessao
from dependencies import (
    buscar_ou_404,
    consulta_do_usuario,
    eh_dono_ou_staff,
    mesa_esta_disponivel,
    pegar_cliente,
    verificar_admin,
    verificar_token,
)
from models import Clientes, Mesas, Reserva, Usuario
from schemas import ReservaResponseSchema, ReservaSchema

reserva_router = APIRouter(prefix="/reservas", tags=["reservas"])


@reserva_router.post("/", response_model=ReservaResponseSchema)
def criar_reserva(
    dados: ReservaSchema,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """
    Reserva uma mesa para o usuário autenticado. É AQUI que um usuário comum
    vira "cliente": na primeira reserva o sistema cria o registro dele (com o
    contato informado) e ele passa a poder abrir comanda e pedir.
    """
    mesa = buscar_ou_404(session, Mesas, dados.id_mesa, "Mesa não encontrada")
    if dados.data_reserva < datetime.now():
        raise HTTPException(status_code=400, detail="Não é possível reservar para uma data/horário que já passou")
    if not mesa_esta_disponivel(session, mesa.id, dados.data_reserva):
        raise HTTPException(
            status_code=400,
            detail="Essa mesa já está reservada nesse dia e horário. Escolha outro horário ou outra mesa.",
        )

    cliente = pegar_cliente(usuario, session)
    if not cliente:
        if not dados.contato:
            raise HTTPException(
                status_code=400,
                detail="Essa é sua primeira reserva: informe 'contato' (telefone) para virar cliente",
            )
        cliente = Clientes(id_usuario=usuario.id, contato=dados.contato)
        session.add(cliente)
        session.flush()  # garante cliente.id antes de criar a reserva

    reserva = Reserva(id_cliente=cliente.id, id_mesa=mesa.id, data_reserva=dados.data_reserva)
    session.add(reserva)
    session.commit()
    session.refresh(reserva)
    return reserva


@reserva_router.get("/", response_model=List[ReservaResponseSchema])
def listar_reservas(session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    """Equipe vê todas as reservas; cliente vê só as próprias."""
    return consulta_do_usuario(session, Reserva, usuario).all()


@reserva_router.post("/cancelar/{id_reserva}")
def cancelar_reserva(
    id_reserva: int,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """Cancela a reserva (a mesa volta a ficar livre naquele horário). Dono, funcionário ou admin."""
    reserva = buscar_ou_404(session, Reserva, id_reserva, "Reserva não encontrada")
    if not eh_dono_ou_staff(usuario, reserva.id_cliente, session):
        raise HTTPException(status_code=403, detail="Você não tem autorização para cancelar essa reserva")

    reserva.status = RESERVA_CANCELADA
    session.commit()
    return {"mensagem": "Reserva cancelada e mesa liberada com sucesso"}


@reserva_router.delete("/{id_reserva}")
def deletar_reserva(id_reserva: int, session: Session = Depends(pegar_sessao), _: Usuario = Depends(verificar_admin)):
    """Exclui a reserva definitivamente. Somente admin."""
    session.delete(buscar_ou_404(session, Reserva, id_reserva, "Reserva não encontrada"))
    session.commit()
    return {"mensagem": "Reserva excluída com sucesso"}
