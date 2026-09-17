from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from dependencies import pegar_sessao, verificar_admin, verificar_staff
from models import Produto, Usuario
from schemas import ProdutoResponseSchema, ProdutoSchema

produto_router = APIRouter(prefix="/produtos", tags=["produtos"])


@produto_router.get("/", response_model=List[ProdutoResponseSchema])
async def listar_produtos(session: Session = Depends(pegar_sessao)):
    """Lista o cardápio. Rota pública — não precisa estar logado para ver o cardápio."""
    return session.query(Produto).all()


@produto_router.post("/", response_model=ProdutoResponseSchema)
async def criar_produto(
    produto_schema: ProdutoSchema,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_staff),
):
    """Adiciona um item ao cardápio. Funcionário ou admin podem criar."""
    produto = Produto(
        nome=produto_schema.nome,
        preco=produto_schema.preco,
        tipo=produto_schema.tipo,
        descricao=produto_schema.descricao,
        disponivel=produto_schema.disponivel if produto_schema.disponivel is not None else True,
        imagem_url=produto_schema.imagem_url,
    )
    session.add(produto)
    session.commit()
    session.refresh(produto)
    return produto


@produto_router.put("/{id_produto}", response_model=ProdutoResponseSchema)
async def editar_produto(
    id_produto: int,
    produto_schema: ProdutoSchema,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_staff),
):
    """Edita um item do cardápio. Funcionário ou admin."""
    produto = session.query(Produto).filter(Produto.id == id_produto).first()
    if not produto:
        raise HTTPException(status_code=404, detail="Produto não encontrado")

    produto.nome = produto_schema.nome
    produto.preco = produto_schema.preco
    produto.tipo = produto_schema.tipo
    produto.descricao = produto_schema.descricao
    produto.imagem_url = produto_schema.imagem_url
    if produto_schema.disponivel is not None:
        produto.disponivel = produto_schema.disponivel

    session.commit()
    session.refresh(produto)
    return produto


@produto_router.delete("/{id_produto}")
async def deletar_produto(
    id_produto: int,
    session: Session = Depends(pegar_sessao),
    usuario: Usuario = Depends(verificar_admin),
):
    """Remove um item do cardápio. Somente admin pode deletar."""
    produto = session.query(Produto).filter(Produto.id == id_produto).first()
    if not produto:
        raise HTTPException(status_code=404, detail="Produto não encontrado")

    session.delete(produto)
    session.commit()
    return {"mensagem": "Produto removido com sucesso"}
