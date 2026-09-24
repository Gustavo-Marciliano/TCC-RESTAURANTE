from datetime import datetime, timedelta, timezone
import secrets
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from jose import jwt
from sqlalchemy.orm import Session

from constants import ADMIN, CLIENTE, FUNCIONARIO
from dependencies import pegar_sessao, verificar_admin, verificar_staff, verificar_token
from main import ACCESS_TOKEN_EXPIRE_MINUTES, ALGORITHM, SECRET_KEY, bcrypt_context
from models import Clientes, Usuario

from email_service import enviar_codigo_recuperacao

from schemas import (
    ClienteDetalheSchema,
    LoginSchema,
    UsuarioResponseSchema,
    UsuarioSchema,
    UsuarioStaffSchema,
    SolicitarResetSchema,
    RedefinirSenhaSchema,
)

auth_router = APIRouter(prefix="/auth", tags=["auth"])



def nome_tipo_usuario(tipo: int) -> str:
    return {CLIENTE: "Cliente", FUNCIONARIO: "Funcionário", ADMIN: "Administrador"}.get(tipo, "Desconhecido")


def criar_token(id_usuario: int, duracao_token: timedelta = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)) -> str:
    data_expiracao = datetime.now(timezone.utc) + duracao_token
    dic_info = {"sub": str(id_usuario), "exp": data_expiracao}  # sub = dono do token | exp = data de expiração
    return jwt.encode(dic_info, SECRET_KEY, ALGORITHM)


def autenticar_usuario(email: str, senha: str, session: Session):
    usuario = session.query(Usuario).filter(Usuario.email == email).first()
    if not usuario:
        return False
    if not bcrypt_context.verify(senha, usuario.senha):
        return False
    return usuario


# dominio/auth/ -> rota de autenticação
@auth_router.get("/")
async def home():
    """Rota padrão de autenticação do sistema."""
    return {"mensagem": "Você acessou a rota de autenticação!", "autenticado": False}


@auth_router.post("/criar_conta", response_model=UsuarioResponseSchema)
async def criar_conta(usuario_schema: UsuarioSchema, session: Session = Depends(pegar_sessao)):
    """
    Cadastro público de usuário. Todo cadastro feito por aqui entra sempre
    como CLIENTE (tipo 0).

    Importante: nesse ponto o usuário ainda NÃO pode fazer pedidos. Ele só se
    torna um "cliente" de fato (com registro na tabela de clientes) quando
    faz a primeira reserva de mesa, através de POST /reservas.
    """
    usuario_existente = session.query(Usuario).filter(Usuario.email == usuario_schema.email).first()
    if usuario_existente:
        raise HTTPException(status_code=400, detail="Já existe um usuário cadastrado com esse e-mail")

    senha_criptografada = bcrypt_context.hash(usuario_schema.senha)
    novo_usuario = Usuario(
        nome=usuario_schema.nome,
        email=usuario_schema.email,
        senha=senha_criptografada,
        ativo=usuario_schema.ativo if usuario_schema.ativo is not None else 1,
        tipo=CLIENTE,
    )
    session.add(novo_usuario)
    session.commit()
    session.refresh(novo_usuario)
    return novo_usuario


@auth_router.post("/criar_funcionario", response_model=UsuarioResponseSchema)
async def criar_funcionario(
    usuario_schema: UsuarioStaffSchema,
    session: Session = Depends(pegar_sessao),
    usuario_logado: Usuario = Depends(verificar_admin),
):
    """
    Cria uma conta de FUNCIONARIO ou ADMIN.
    Só o admin pode criar esse tipo de conta (funcionário não tem esse poder).
    """
    if usuario_schema.tipo not in (FUNCIONARIO, ADMIN):
        raise HTTPException(status_code=400, detail="Tipo inválido. Use 1 para funcionário ou 2 para administrador")

    usuario_existente = session.query(Usuario).filter(Usuario.email == usuario_schema.email).first()
    if usuario_existente:
        raise HTTPException(status_code=400, detail="Já existe um usuário cadastrado com esse e-mail")

    senha_criptografada = bcrypt_context.hash(usuario_schema.senha)
    novo_usuario = Usuario(
        nome=usuario_schema.nome,
        email=usuario_schema.email,
        senha=senha_criptografada,
        ativo=usuario_schema.ativo if usuario_schema.ativo is not None else 1,
        tipo=usuario_schema.tipo,
    )
    session.add(novo_usuario)
    session.commit()
    session.refresh(novo_usuario)
    return novo_usuario


@auth_router.get("/usuarios", response_model=List[UsuarioResponseSchema])
async def listar_usuarios(session: Session = Depends(pegar_sessao), usuario_logado: Usuario = Depends(verificar_admin)):
    """Lista todos os usuários cadastrados. Somente admin."""
    return session.query(Usuario).all()


@auth_router.get("/me", response_model=UsuarioResponseSchema)
async def meus_dados(usuario_logado: Usuario = Depends(verificar_token)):
    """Retorna os dados do usuário autenticado no momento."""
    return usuario_logado


@auth_router.get("/clientes/{id_cliente}", response_model=ClienteDetalheSchema)
async def buscar_cliente(
    id_cliente: int,
    session: Session = Depends(pegar_sessao),
    usuario_logado: Usuario = Depends(verificar_staff),
):
    """Busca nome, email, contato e tipo de um cliente pelo id do cliente. Acesso: funcionário ou admin."""
    cliente = session.query(Clientes).filter(Clientes.id == id_cliente).first()
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")

    usuario = cliente.usuario  # relationship já definida em Clientes -> Usuario

    return ClienteDetalheSchema(
        nome=usuario.nome,
        email=usuario.email,
        contato=cliente.contato,
        tipo=usuario.tipo,
    )

@auth_router.delete("/usuarios/{id_usuario}")
async def excluir_conta(
    id_usuario: int,
    session: Session = Depends(pegar_sessao),
    usuario_logado: Usuario = Depends(verificar_admin),
):
    """
    Exclui um cadastro de usuário (e, em cascata, o cliente/reservas/pedidos
    ligados a ele). Somente admin tem permissão para deletar cadastros.
    """
    usuario = session.query(Usuario).filter(Usuario.id == id_usuario).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    if usuario.id == usuario_logado.id:
        raise HTTPException(status_code=400, detail="Você não pode excluir a própria conta enquanto está logado nela")

    session.delete(usuario)
    session.commit()
    return {"mensagem": "Usuário deletado com sucesso!"}

@auth_router.post("/login")
async def login(login_schema: LoginSchema, session: Session = Depends(pegar_sessao)):
    usuario = autenticar_usuario(login_schema.email, login_schema.senha, session)
    if not usuario:
        raise HTTPException(status_code=400, detail="Usuário não encontrado ou credenciais inválidas")

    access_token = criar_token(usuario.id)
    refresh_token = criar_token(usuario.id, duracao_token=timedelta(days=7))
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
        "tipo_usuario": nome_tipo_usuario(usuario.tipo),
    }


@auth_router.post("/login-form")
async def login_form(dados_formulario: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(pegar_sessao)):
    """Mesma coisa que /login, mas no formato de formulário (usado pelo botão 'Authorize' do Swagger)."""
    usuario = autenticar_usuario(dados_formulario.username, dados_formulario.password, session)
    if not usuario:
        raise HTTPException(status_code=400, detail="Usuário não encontrado ou credenciais inválidas")

    access_token = criar_token(usuario.id)
    refresh_token = criar_token(usuario.id, duracao_token=timedelta(days=7))
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
    }

@auth_router.post("/solicitar-reset")
async def solicitar_reset(
    dados: SolicitarResetSchema,
    session: Session = Depends(pegar_sessao)
):
    print(f"[solicitar-reset] Requisição recebida para o e-mail: {dados.email}")

    usuario = session.query(Usuario).filter(
        Usuario.email == dados.email
    ).first()

    if not usuario:
        print(f"[solicitar-reset] Nenhum usuário encontrado com o e-mail {dados.email}")
        raise HTTPException(
            status_code=404,
            detail="Usuário não encontrado"
        )

    print(f"[solicitar-reset] Usuário encontrado: {usuario.nome} (id={usuario.id})")

    # Gera um código aleatório de 6 números
    codigo = f"{secrets.randbelow(1000000):06d}"

    # Código válido por 10 minutos
    expiracao = datetime.now() + timedelta(minutes=10)

    # Envia o código por e-mail
    try:
        enviar_codigo_recuperacao(
            destinatario=usuario.email,
            codigo=codigo,
            nome=usuario.nome
        )

    except Exception as e:
        print(f"[solicitar-reset] Falha ao enviar e-mail: {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Não foi possível enviar o e-mail de recuperação. Verifique a configuração do e-mail do servidor."
        )

    # Só salva o código depois que o e-mail foi enviado
    usuario.codigo_reset = codigo
    usuario.codigo_reset_expira = expiracao

    session.commit()

    print(f"[solicitar-reset] Código salvo e e-mail enviado para {usuario.email}")

    return {
        "mensagem": "Código de recuperação enviado para o seu e-mail"
    }
    
@auth_router.post("/redefinir-senha")
async def redefinir_senha(
    dados: RedefinirSenhaSchema,
    session: Session = Depends(pegar_sessao)
):
    print(f"[redefinir-senha] Requisição recebida para o e-mail: {dados.email}")

    usuario = session.query(Usuario).filter(
        Usuario.email == dados.email
    ).first()

    if not usuario:
        raise HTTPException(
            status_code=404,
            detail="Usuário não encontrado"
        )

    # Verifica se existe código
    if not usuario.codigo_reset:
        raise HTTPException(
            status_code=400,
            detail="Nenhum código de recuperação foi solicitado"
        )
        
    # Impede redefinir para a mesma senha que já está em uso
    if bcrypt_context.verify(dados.nova_senha, usuario.senha):
        raise HTTPException(
            status_code=400,
            detail="A nova senha deve ser diferente da senha atual"
        )
        
    # Verifica se o código expirou
    if not usuario.codigo_reset_expira:
        raise HTTPException(
            status_code=400,
            detail="Código de recuperação inválido"
        )

    if datetime.now() > usuario.codigo_reset_expira:
        usuario.codigo_reset = None
        usuario.codigo_reset_expira = None

        session.commit()

        raise HTTPException(
            status_code=400,
            detail="Código de recuperação expirado"
        )

    # Verifica se o código digitado é o mesmo que foi gerado
    if usuario.codigo_reset != dados.codigo:
        raise HTTPException(
            status_code=400,
            detail="Código de recuperação incorreto"
        )

    # Criptografa a nova senha
    usuario.senha = bcrypt_context.hash(dados.nova_senha)

    # Invalida o código depois de usado
    usuario.codigo_reset = None
    usuario.codigo_reset_expira = None

    session.commit()

    return {
        "mensagem": "Senha redefinida com sucesso"
    }
    
@auth_router.get("/refresh")
async def use_refresh_token(usuario: Usuario = Depends(verificar_token)):
    access_token = criar_token(usuario.id)
    return {
        "access_token": access_token,
        "token_type": "Bearer",
    }
