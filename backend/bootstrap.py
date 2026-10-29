"""Dados mínimos criados no primeiro start: tabelas, conta admin e comandas."""
import logging

import settings
import security
from constants import ADMIN, COMANDA_LIVRE, TOTAL_COMANDAS
from database import Base, SessionLocal, db
from models import Comanda, Usuario

logger = logging.getLogger(__name__)


def criar_dados_iniciais() -> None:
    # Rede de segurança para banco novo; mudanças em tabelas existentes seguem no alembic
    Base.metadata.create_all(bind=db)

    with SessionLocal() as session:
        if not session.query(Usuario).filter(Usuario.tipo == ADMIN).first():
            session.add(
                Usuario(
                    nome=settings.ADMIN_NOME,
                    email=settings.ADMIN_EMAIL,
                    senha=security.gerar_hash(settings.ADMIN_SENHA),
                    tipo=ADMIN,
                )
            )
            logger.warning("Nenhum admin encontrado: conta criada com o e-mail %s", settings.ADMIN_EMAIL)
            if settings.ADMIN_SENHA == "admin123":
                logger.warning("ATENÇÃO: a senha é a padrão (admin123). Defina ADMIN_SENHA ou crie outro admin e exclua este.")

        if session.query(Comanda).count() == 0:
            session.add_all(Comanda(numero=n, status=COMANDA_LIVRE) for n in range(1, TOTAL_COMANDAS + 1))
            logger.info("%s comandas criadas (nº 1 a %s).", TOTAL_COMANDAS, TOTAL_COMANDAS)

        session.commit()
