from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import false
from sqlalchemy.orm import Session

import security
from constants import ADMIN, FUNCIONARIO, RESERVA_ATIVA, RESERVA_DURACAO_HORAS
from database import pegar_sessao
from models import Clientes, Reserva, Usuario

# auto_error=False: o token pode vir pelo cookie OU pelo cabeçalho Authorization
# (o cabeçalho é usado pelo botão "Authorize" do /docs e pelos testes).
oauth2_schema = OAuth2PasswordBearer(tokenUrl="auth/login-form", auto_error=False)

_METODOS_SEGUROS = {"GET", "HEAD", "OPTIONS"}


# ---------------------------------------------------------------------------
# Autenticação
# ---------------------------------------------------------------------------
def protecao_csrf(request: Request) -> None:
    """
    Quando a autenticação vem de COOKIE, pedidos que alteram dados precisam do
    cabeçalho "X-Requested-With: fetch". Outro site não consegue enviá-lo sem
    passar pelo CORS, o que barra ataques CSRF. O front (api.js) já envia.
    """
    if request.method not in _METODOS_SEGUROS and request.headers.get("X-Requested-With") != "fetch":
        raise HTTPException(status_code=403, detail="Requisição bloqueada: cabeçalho de segurança ausente")


def verificar_token(
    request: Request,
    token_bearer: Optional[str] = Depends(oauth2_schema),
    session: Session = Depends(pegar_sessao),
) -> Usuario:
    if token_bearer:
        token = token_bearer
    else:
        token = request.cookies.get(security.COOKIE_ACESSO)
        if token:
            protecao_csrf(request)

    if not token:
        raise HTTPException(status_code=401, detail="Não autenticado")

    id_usuario = security.ler_token(token, security.ACESSO)
    if id_usuario is None:
        raise HTTPException(status_code=401, detail="Acesso negado, verifique a validade do token")

    usuario = session.get(Usuario, id_usuario)
    if not usuario:
        raise HTTPException(status_code=401, detail="Acesso inválido")
    if not usuario.ativo:
        raise HTTPException(status_code=401, detail="Usuário inativo")
    return usuario


def eh_staff(usuario: Usuario) -> bool:
    return usuario.tipo in (FUNCIONARIO, ADMIN)


def verificar_admin(usuario: Usuario = Depends(verificar_token)) -> Usuario:
    """Só deixa passar o ADMIN. Excluir qualquer coisa é sempre admin-only."""
    if usuario.tipo != ADMIN:
        raise HTTPException(status_code=403, detail="Apenas administradores podem realizar essa ação")
    return usuario


def verificar_staff(usuario: Usuario = Depends(verificar_token)) -> Usuario:
    """Só deixa passar FUNCIONARIO ou ADMIN (ações operacionais do dia a dia)."""
    if not eh_staff(usuario):
        raise HTTPException(status_code=403, detail="Apenas funcionários ou administradores podem realizar essa ação")
    return usuario


# ---------------------------------------------------------------------------
# Buscas reutilizadas pelas rotas
# ---------------------------------------------------------------------------
def buscar_ou_404(session: Session, modelo, id_registro: int, mensagem: str):
    registro = session.get(modelo, id_registro)
    if not registro:
        raise HTTPException(status_code=404, detail=mensagem)
    return registro


def pegar_cliente(usuario: Usuario, session: Session) -> Optional[Clientes]:
    """
    Registro de "cliente" do usuário. Só existe depois da primeira reserva;
    antes disso ele é só um usuário comum (tipo CLIENTE) sem poder fazer pedidos.
    """
    return session.query(Clientes).filter(Clientes.id_usuario == usuario.id).first()


def exigir_cliente(usuario: Usuario, session: Session) -> Clientes:
    cliente = pegar_cliente(usuario, session)
    if not cliente:
        raise HTTPException(status_code=400, detail="Você ainda não é cliente. Faça uma reserva primeiro")
    return cliente


def eh_dono_ou_staff(usuario: Usuario, id_cliente_dono: int, session: Session) -> bool:
    if eh_staff(usuario):
        return True
    cliente = pegar_cliente(usuario, session)
    return cliente is not None and cliente.id == id_cliente_dono


def consulta_do_usuario(session: Session, modelo, usuario: Usuario):
    """Equipe enxerga tudo; cliente só os registros ligados ao próprio id_cliente."""
    consulta = session.query(modelo)
    if eh_staff(usuario):
        return consulta
    cliente = pegar_cliente(usuario, session)
    if cliente is None:
        return consulta.filter(false())
    return consulta.filter(modelo.id_cliente == cliente.id)


def mesa_esta_disponivel(
    session: Session,
    id_mesa: int,
    data_reserva: datetime,
    ignorar_reserva_id: Optional[int] = None,
) -> bool:
    """
    Diz se a mesa está livre em 'data_reserva'. Em vez de um campo fixo
    "reservada/disponível" (que travaria a mesa para sempre), checa se existe
    outra reserva ATIVA da mesma mesa dentro de RESERVA_DURACAO_HORAS ao redor
    do horário pedido. Reservas em dias diferentes nunca conflitam.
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
