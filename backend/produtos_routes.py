from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import pegar_sessao
from dependencies import buscar_ou_404, verificar_admin, verificar_staff
from models import Produto, Usuario
from schemas import ProdutoResponseSchema, ProdutoSchema

produto_router = APIRouter(prefix="/produtos", tags=["produtos"])


@produto_router.get("/", response_model=List[ProdutoResponseSchema])
def listar_produtos(session: Session = Depends(pegar_sessao)):
    """Cardápio. Rota pública: não precisa estar logado."""
    return session.query(Produto).all()


@produto_router.post("/", response_model=ProdutoResponseSchema)
def criar_produto(dados: ProdutoSchema, session: Session = Depends(pegar_sessao), _: Usuario = Depends(verificar_staff)):
    """Adiciona item ao cardápio. Funcionário ou admin."""
    produto = Produto(**dados.model_dump(exclude={"disponivel"}), disponivel=dados.disponivel is not False)
    session.add(produto)
    session.commit()
    session.refresh(produto)
    return produto


@produto_router.put("/{id_produto}", response_model=ProdutoResponseSchema)
def editar_produto(
    id_produto: int,
    dados: ProdutoSchema,
    session: Session = Depends(pegar_sessao),
    _: Usuario = Depends(verificar_staff),
):
    """Edita item do cardápio. Funcionário ou admin."""
    produto = buscar_ou_404(session, Produto, id_produto, "Produto não encontrado")
    for campo, valor in dados.model_dump(exclude={"disponivel"}).items():
        setattr(produto, campo, valor)
    if dados.disponivel is not None:
        produto.disponivel = dados.disponivel

    session.commit()
    session.refresh(produto)
    return produto


@produto_router.delete("/{id_produto}")
def deletar_produto(id_produto: int, session: Session = Depends(pegar_sessao), _: Usuario = Depends(verificar_admin)):
    """Remove item do cardápio. Somente admin."""
    session.delete(buscar_ou_404(session, Produto, id_produto, "Produto não encontrado"))
    session.commit()
    return {"mensagem": "Produto removido com sucesso"}
