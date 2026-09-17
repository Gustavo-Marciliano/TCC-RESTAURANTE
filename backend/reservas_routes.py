from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from constants import ADMIN, FUNCIONARIO, RESERVA_CANCELADA
from dependencies import mesa_esta_disponivel, pegar_cliente, pegar_sessao, verificar_admin, verificar_token
from models import Clientes, Mesas, Reserva, Usuario
from schemas import ReservaResponseSchema, ReservaSchema

reserva_router = APIRouter(prefix="/reservas", tags=["reservas"])


@reserva_router.post("/", response_model=ReservaResponseSchema)
async def criar_reserva(
    reserva_schema: ReservaSchema,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """
    Cria uma reserva de mesa para o usuário autenticado.

    É AQUI que um usuário comum vira "cliente" de verdade: na primeira
    reserva, o sistema cria automaticamente o registro dele na tabela de
    clientes (usando o telefone/contato informado). A partir desse momento
    ele passa a poder abrir comanda e fazer pedidos.
    """
    mesa = session.query(Mesas).filter(Mesas.id == reserva_schema.id_mesa).first()
    if not mesa:
        raise HTTPException(status_code=404, detail="Mesa não encontrada")
    if reserva_schema.data_reserva < datetime.now():
        raise HTTPException(
            status_code=400,
            detail="Não é possível reservar para uma data/horário que já passou",
        )
    if not mesa_esta_disponivel(session, mesa.id, reserva_schema.data_reserva):
        raise HTTPException(
            status_code=400,
            detail="Essa mesa já está reservada nesse dia e horário. Escolha outro horário ou outra mesa.",
        )

    cliente = pegar_cliente(usuario, session)
    if not cliente:
        if not reserva_schema.contato:
            raise HTTPException(
                status_code=400,
                detail="Essa é sua primeira reserva: informe 'contato' (telefone) para virar cliente",
            )
        cliente = Clientes(id_usuario=usuario.id, contato=reserva_schema.contato)
        session.add(cliente)
        session.flush()  # garante que cliente.id já existe antes de criar a reserva

    reserva = Reserva(id_cliente=cliente.id, id_mesa=mesa.id, data_reserva=reserva_schema.data_reserva)
    session.add(reserva)
    session.commit()
    session.refresh(reserva)
    return reserva


@reserva_router.get("/", response_model=List[ReservaResponseSchema])
async def listar_reservas(session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    """Funcionário/admin veem todas as reservas. Cliente vê somente as próprias."""
    if usuario.tipo in (FUNCIONARIO, ADMIN):
        return session.query(Reserva).all()

    cliente = pegar_cliente(usuario, session)
    if not cliente:
        return []
    return session.query(Reserva).filter(Reserva.id_cliente == cliente.id).all()


@reserva_router.post("/cancelar/{id_reserva}")
async def cancelar_reserva(
    id_reserva: int,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """Cancela uma reserva e libera a mesa de volta para disponível. Dono da reserva, funcionário ou admin."""
    reserva = session.query(Reserva).filter(Reserva.id == id_reserva).first()
    if not reserva:
        raise HTTPException(status_code=404, detail="Reserva não encontrada")

    cliente = pegar_cliente(usuario, session)
    eh_dono = cliente is not None and cliente.id == reserva.id_cliente
    if not eh_dono and usuario.tipo not in (FUNCIONARIO, ADMIN):
        raise HTTPException(status_code=403, detail="Você não tem autorização para cancelar essa reserva")

    reserva.status = RESERVA_CANCELADA
    session.commit()
    return {"mensagem": "Reserva cancelada e mesa liberada com sucesso"}


@reserva_router.delete("/{id_reserva}")
async def deletar_reserva(
    id_reserva: int,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_admin),
):
    """Exclui definitivamente uma reserva do banco. Somente admin."""
    reserva = session.query(Reserva).filter(Reserva.id == id_reserva).first()
    if not reserva:
        raise HTTPException(status_code=404, detail="Reserva não encontrada")

    session.delete(reserva)
    session.commit()
    return {"mensagem": "Reserva excluída com sucesso"}
