from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from constants import MESA_DISPONIVEL, MESA_RESERVADA
from database import pegar_sessao
from dependencies import buscar_ou_404, mesa_esta_disponivel, verificar_admin, verificar_token
from models import Mesas, Usuario
from schemas import MesaResponseSchema, MesaSchema

mesa_router = APIRouter(prefix="/mesas", tags=["mesas"])


@mesa_router.get("/", response_model=List[MesaResponseSchema])
def listar_mesas(
    data_reserva: Optional[datetime] = None,
    session: Session = Depends(pegar_sessao),
    _: Usuario = Depends(verificar_token),
):
    """
    Lista as mesas. Com ?data_reserva=2026-09-20T19:00:00, o status de cada
    mesa é calculado para aquele horário (uma mesa reservada amanhã aparece
    disponível depois de amanhã). Sem data, devolve o status salvo no banco.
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
def criar_mesa(dados: MesaSchema, session: Session = Depends(pegar_sessao), _: Usuario = Depends(verificar_admin)):
    """Cadastra uma mesa. Somente admin."""
    if session.query(Mesas).filter(Mesas.numero == dados.numero).first():
        raise HTTPException(status_code=400, detail="Já existe uma mesa com esse número")

    mesa = Mesas(numero=dados.numero, capacidade=dados.capacidade)
    session.add(mesa)
    session.commit()
    session.refresh(mesa)
    return mesa


@mesa_router.delete("/{id_mesa}")
def deletar_mesa(id_mesa: int, session: Session = Depends(pegar_sessao), _: Usuario = Depends(verificar_admin)):
    """Remove uma mesa. Somente admin."""
    session.delete(buscar_ou_404(session, Mesas, id_mesa, "Mesa não encontrada"))
    session.commit()
    return {"mensagem": "Mesa removida com sucesso"}
