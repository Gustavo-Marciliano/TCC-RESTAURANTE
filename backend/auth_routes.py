import logging
import secrets
import time
from collections import defaultdict
from datetime import datetime, timedelta
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

import security
from constants import ADMIN, COMANDA_OCUPADA, CLIENTE, FUNCIONARIO, NOME_TIPO_USUARIO
from database import pegar_sessao
from dependencies import buscar_ou_404, protecao_csrf, verificar_admin, verificar_staff, verificar_token
from email_service import enviar_codigo_recuperacao
from models import Clientes, Comanda, Usuario
from schemas import (
    ClienteDetalheSchema,
    LoginSchema,
    RedefinirSenhaSchema,
    SolicitarResetSchema,
    UsuarioResponseSchema,
    UsuarioSchema,
    UsuarioStaffSchema,
)

logger = logging.getLogger(__name__)
auth_router = APIRouter(prefix="/auth", tags=["auth"])

CODIGO_RESET_VALIDADE = timedelta(minutes=10)
INTERVALO_NOVO_CODIGO = timedelta(minutes=1)
MAX_TENTATIVAS_RESET = 5  # palpites de código por e-mail, dentro da validade do código


def _criar_usuario(session: Session, dados: UsuarioSchema, tipo: int, ativo: int = 1) -> Usuario:
    if session.query(Usuario).filter(Usuario.email == dados.email).first():
        raise HTTPException(status_code=400, detail="Já existe um usuário cadastrado com esse e-mail")

    usuario = Usuario(nome=dados.nome, email=dados.email, senha=security.gerar_hash(dados.senha), ativo=ativo, tipo=tipo)
    session.add(usuario)
    session.commit()
    session.refresh(usuario)
    return usuario


def _autenticar(email: str, senha: str, session: Session) -> Usuario:
    usuario = session.query(Usuario).filter(Usuario.email == email).first()
    if not usuario or not security.verificar_senha(senha, usuario.senha):
        raise HTTPException(status_code=400, detail="Usuário não encontrado ou credenciais inválidas")
    if not usuario.ativo:
        raise HTTPException(status_code=403, detail="Conta inativa. Fale com a administração")
    return usuario


# ---------------------------------------------------------------------------
# Cadastro e gestão de usuários
# ---------------------------------------------------------------------------
@auth_router.post("/criar_conta", response_model=UsuarioResponseSchema)
def criar_conta(dados: UsuarioSchema, session: Session = Depends(pegar_sessao)):
    """
    Cadastro público: sempre entra como CLIENTE. O usuário só vira "cliente"
    de fato (podendo abrir comanda e pedir) ao fazer a primeira reserva.
    """
    return _criar_usuario(session, dados, CLIENTE)


@auth_router.post("/criar_funcionario", response_model=UsuarioResponseSchema)
def criar_funcionario(
    dados: UsuarioStaffSchema,
    session: Session = Depends(pegar_sessao),
    _: Usuario = Depends(verificar_admin),
):
    """Cria conta de FUNCIONARIO ou ADMIN. Somente admin."""
    if dados.tipo not in (FUNCIONARIO, ADMIN):
        raise HTTPException(status_code=400, detail="Tipo inválido. Use 1 para funcionário ou 2 para administrador")
    return _criar_usuario(session, dados, dados.tipo, dados.ativo)


@auth_router.get("/usuarios", response_model=List[UsuarioResponseSchema])
def listar_usuarios(session: Session = Depends(pegar_sessao), _: Usuario = Depends(verificar_admin)):
    """Lista todos os usuários. Somente admin."""
    return session.query(Usuario).all()


@auth_router.get("/me", response_model=UsuarioResponseSchema)
def meus_dados(usuario: Usuario = Depends(verificar_token)):
    return usuario


@auth_router.get("/clientes/{id_cliente}", response_model=ClienteDetalheSchema)
def buscar_cliente(
    id_cliente: int,
    session: Session = Depends(pegar_sessao),
    _: Usuario = Depends(verificar_staff),
):
    """Nome, e-mail, contato e tipo de um cliente. Funcionário ou admin."""
    cliente = buscar_ou_404(session, Clientes, id_cliente, "Cliente não encontrado")
    return ClienteDetalheSchema(
        nome=cliente.usuario.nome,
        email=cliente.usuario.email,
        contato=cliente.contato,
        tipo=cliente.usuario.tipo,
    )


@auth_router.delete("/usuarios/{id_usuario}")
def excluir_conta(
    id_usuario: int,
    session: Session = Depends(pegar_sessao),
    admin: Usuario = Depends(verificar_admin),
):
    """Exclui o usuário e, em cascata, cliente/reservas/pedidos. Somente admin."""
    usuario = buscar_ou_404(session, Usuario, id_usuario, "Usuário não encontrado")
    if usuario.id == admin.id:
        raise HTTPException(status_code=400, detail="Você não pode excluir a própria conta enquanto está logado nela")

    # Comandas abertas por esse cliente voltam a ficar livres (senão ficariam
    # ocupadas para sempre, sem dono).
    if usuario.cliente:
        for comanda in session.query(Comanda).filter(
            Comanda.id_cliente == usuario.cliente.id, Comanda.status == COMANDA_OCUPADA
        ):
            comanda.liberar()

    session.delete(usuario)
    session.commit()
    return {"mensagem": "Usuário deletado com sucesso!"}


# ---------------------------------------------------------------------------
# Sessão (login por cookie HttpOnly)
# ---------------------------------------------------------------------------
@auth_router.post("/login")
def login(dados: LoginSchema, response: Response, session: Session = Depends(pegar_sessao)):
    """Valida as credenciais e grava a sessão em cookies HttpOnly (o token nunca vai no corpo)."""
    usuario = _autenticar(dados.email, dados.senha, session)
    security.definir_cookies_sessao(response, usuario.id)
    return {"nome": usuario.nome, "tipo_usuario": NOME_TIPO_USUARIO.get(usuario.tipo, "Desconhecido")}


@auth_router.post("/login-form")
def login_form(dados: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(pegar_sessao)):
    """Só para o botão 'Authorize' do /docs e para testes: devolve o token no corpo, sem cookies."""
    usuario = _autenticar(dados.username, dados.password, session)
    return {"access_token": security.criar_token(usuario.id), "token_type": "bearer"}


@auth_router.post("/refresh", dependencies=[Depends(protecao_csrf)])
def renovar_sessao(request: Request, response: Response, session: Session = Depends(pegar_sessao)):
    """Troca o cookie de acesso vencido por um novo, usando o cookie de renovação (7 dias)."""
    id_usuario = security.ler_token(request.cookies.get(security.COOKIE_RENOVACAO), security.RENOVACAO)
    usuario = session.get(Usuario, id_usuario) if id_usuario else None
    if not usuario or not usuario.ativo:
        raise HTTPException(status_code=401, detail="Sessão expirada. Entre novamente")

    security.definir_cookie_acesso(response, usuario.id)
    return {"mensagem": "Sessão renovada"}


@auth_router.post("/logout", dependencies=[Depends(protecao_csrf)])
def logout(response: Response):
    security.apagar_cookies_sessao(response)
    return {"mensagem": "Sessão encerrada"}


# ---------------------------------------------------------------------------
# Recuperação de senha (código de 6 dígitos por e-mail)
# ---------------------------------------------------------------------------
_tentativas_reset: dict = defaultdict(list)  # e-mail -> instantes dos palpites (em memória)


def _registrar_tentativa_reset(email: str) -> None:
    """Limita os palpites de código: sem isso, 1 milhão de combinações seriam testáveis em minutos."""
    agora = time.monotonic()
    recentes = [t for t in _tentativas_reset[email] if agora - t < CODIGO_RESET_VALIDADE.total_seconds()]
    if len(recentes) >= MAX_TENTATIVAS_RESET:
        raise HTTPException(status_code=429, detail="Muitas tentativas. Aguarde alguns minutos e peça um novo código")
    recentes.append(agora)
    _tentativas_reset[email] = recentes


@auth_router.post("/solicitar-reset")
def solicitar_reset(dados: SolicitarResetSchema, session: Session = Depends(pegar_sessao)):
    # Resposta igual exista ou não o e-mail: ninguém descobre quem tem conta.
    resposta = {"mensagem": "Se o e-mail estiver cadastrado, enviamos um código de recuperação"}

    usuario = session.query(Usuario).filter(Usuario.email == dados.email).first()
    if not usuario:
        return resposta

    agora = datetime.now()
    if usuario.codigo_reset_expira and usuario.codigo_reset_expira - agora > CODIGO_RESET_VALIDADE - INTERVALO_NOVO_CODIGO:
        return resposta  # código enviado há menos de 1 minuto: evita disparar e-mails em sequência

    codigo = f"{secrets.randbelow(1_000_000):06d}"
    try:
        enviar_codigo_recuperacao(destinatario=usuario.email, codigo=codigo, nome=usuario.nome)
    except Exception:
        logger.exception("Falha ao enviar e-mail de recuperação (usuário id=%s)", usuario.id)
        raise HTTPException(
            status_code=500,
            detail="Não foi possível enviar o e-mail de recuperação. Verifique a configuração do e-mail do servidor.",
        )

    # Só grava o código depois que o e-mail saiu
    usuario.codigo_reset = codigo
    usuario.codigo_reset_expira = agora + CODIGO_RESET_VALIDADE
    session.commit()
    return resposta


@auth_router.post("/redefinir-senha")
def redefinir_senha(dados: RedefinirSenhaSchema, session: Session = Depends(pegar_sessao)):
    def codigo_invalido():
        return HTTPException(status_code=400, detail="Código inválido ou expirado")

    usuario = session.query(Usuario).filter(Usuario.email == dados.email).first()
    if not usuario or not usuario.codigo_reset or not usuario.codigo_reset_expira:
        raise codigo_invalido()

    _registrar_tentativa_reset(usuario.email)

    if datetime.now() > usuario.codigo_reset_expira:
        usuario.codigo_reset = usuario.codigo_reset_expira = None
        session.commit()
        raise codigo_invalido()

    if not secrets.compare_digest(usuario.codigo_reset.encode(), dados.codigo.encode()):
        raise codigo_invalido()

    if security.verificar_senha(dados.nova_senha, usuario.senha):
        raise HTTPException(status_code=400, detail="A nova senha deve ser diferente da senha atual")

    usuario.senha = security.gerar_hash(dados.nova_senha)
    usuario.codigo_reset = usuario.codigo_reset_expira = None  # código de uso único
    session.commit()
    _tentativas_reset.pop(usuario.email, None)
    return {"mensagem": "Senha redefinida com sucesso"}
