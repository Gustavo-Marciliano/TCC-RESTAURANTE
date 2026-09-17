from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from constants import MESA_DISPONIVEL, MESA_RESERVADA
from dependencies import mesa_esta_disponivel, pegar_sessao, verificar_admin, verificar_token
from models import Mesas, Usuario
from schemas import MesaResponseSchema, MesaSchema

mesa_router = APIRouter(prefix="/mesas", tags=["mesas"])


@mesa_router.get("/", response_model=List[MesaResponseSchema])
async def listar_mesas(
    data_reserva: Optional[datetime] = None,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_token),
):
    """
    Lista todas as mesas do restaurante.

    Se 'data_reserva' for informado (ex.: ?data_reserva=2026-09-20T19:00:00),
    o status de cada mesa é calculado NA HORA para aquele dia/horário
    específico, e não a partir de um campo fixo no banco — assim uma mesa
    reservada para amanhã aparece disponível para depois de amanhã. Sem
    'data_reserva', devolve as mesas com o status "estático" salvo no banco.
    """
    mesas = session.query(Mesas).all()
    if data_reserva is None:
        return mesas

    return [
        MesaResponseSchema(
            id=mesa.id,
            numero=mesa.numero,
            capacidade=mesa.capacidade,
            status=MESA_DISPONIVEL if mesa_esta_disponivel(session, mesa.id, data_reserva) else MESA_RESERVADA,
        )
        for mesa in mesas
    ]


@mesa_router.post("/", response_model=MesaResponseSchema)
async def criar_mesa(
    mesa_schema: MesaSchema,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_admin),
):
    """Cadastra uma nova mesa física. Somente admin."""
    mesa_existente = session.query(Mesas).filter(Mesas.numero == mesa_schema.numero).first()
    if mesa_existente:
        raise HTTPException(status_code=400, detail="Já existe uma mesa com esse número")

    mesa = Mesas(numero=mesa_schema.numero, capacidade=mesa_schema.capacidade, status=MESA_DISPONIVEL)
    session.add(mesa)
    session.commit()
    session.refresh(mesa)
    return mesa


@mesa_router.delete("/{id_mesa}")
async def deletar_mesa(
    id_mesa: int,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_admin),
):
    """Remove uma mesa. Somente admin."""
    mesa = session.query(Mesas).filter(Mesas.id == id_mesa).first()
    if not mesa:
        raise HTTPException(status_code=404, detail="Mesa não encontrada")

    session.delete(mesa)
    session.commit()
    return {"mensagem": "Mesa removida com sucesso"}
