from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException
from jose import JWTError, jwt
from sqlalchemy.orm import Session, sessionmaker

from constants import ADMIN, FUNCIONARIO, RESERVA_ATIVA, RESERVA_DURACAO_HORAS
from models import Clientes, Reserva, Usuario, db
from main import ALGORITHM, SECRET_KEY, oauth2_schema


def pegar_sessao():
    try:
        Session = sessionmaker(bind=db)
        session = Session()
        yield session
    finally:
        session.close()


def verificar_token(token: str = Depends(oauth2_schema), session: Session = Depends(pegar_sessao)) -> Usuario:
    try:
        dic_info = jwt.decode(token, SECRET_KEY, ALGORITHM)
        id_usuario = int(dic_info.get("sub"))
    except JWTError:
        raise HTTPException(status_code=401, detail="Acesso negado, verifique a validade do token")

    usuario = session.query(Usuario).filter(Usuario.id == id_usuario).first()
    if not usuario:
        raise HTTPException(status_code=401, detail="Acesso inválido")
    if not usuario.ativo:
        raise HTTPException(status_code=401, detail="Usuário inativo")
    return usuario


def verificar_admin(usuario: Usuario = Depends(verificar_token)) -> Usuario:
    """Só deixa passar se o usuário logado for ADMIN."""
    if usuario.tipo != ADMIN:
        raise HTTPException(status_code=403, detail="Apenas administradores podem realizar essa ação")
    return usuario


def verificar_staff(usuario: Usuario = Depends(verificar_token)) -> Usuario:
    """
    Só deixa passar se o usuário logado for FUNCIONARIO ou ADMIN.
    Usado nas ações operacionais do dia a dia (gerenciar comandas, cardápio,
    andamento de pedidos). O funcionário nunca tem permissão pra deletar nada
    (isso é sempre admin-only) — ver verificar_admin.
    """
    if usuario.tipo not in (FUNCIONARIO, ADMIN):
        raise HTTPException(status_code=403, detail="Apenas funcionários ou administradores podem realizar essa ação")
    return usuario


def pegar_cliente(usuario: Usuario, session: Session) -> Optional[Clientes]:
    """
    Retorna o registro de "cliente" do usuário, se existir.
    Só existe depois que o usuário faz a primeira reserva — antes disso ele é
    só um "usuario" comum (tipo CLIENTE) sem poder fazer pedidos.
    """
    return session.query(Clientes).filter(Clientes.id_usuario == usuario.id).first()


def mesa_esta_disponivel(
    session: Session,
    id_mesa: int,
    data_reserva: datetime,
    ignorar_reserva_id: Optional[int] = None,
) -> bool:
    """
    Diz se a mesa está livre para uma reserva em 'data_reserva'.

    Em vez de usar um campo fixo "reservada/disponível" na mesa (que travaria
    a mesa pra sempre depois da primeira reserva), a disponibilidade é
    calculada checando se já existe outra reserva ATIVA para essa mesa dentro
    de uma janela de RESERVA_DURACAO_HORAS ao redor do horário pedido. Assim,
    reservar a mesa 5 para amanhã às 19h não impede reservá-la para depois de
    amanhã — só bloqueia horários próximos no MESMO dia.
    """
    janela = timedelta(hours=RESERVA_DURACAO_HORAS)
    consulta = session.query(Reserva).filter(
        Reserva.id_mesa == id_mesa,
        Reserva.status == RESERVA_ATIVA,
        Reserva.data_reserva > data_reserva - janela,
        Reserva.data_reserva < data_reserva + janela,
    )
    if ignorar_reserva_id is not None:
        consulta = consulta.filter(Reserva.id != ignorar_reserva_id)
    return consulta.first() is None
