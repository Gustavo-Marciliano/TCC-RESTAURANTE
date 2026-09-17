# Script para copiar os dados do banco.db (SQLite local) para o Postgres.
#
# COMO RODAR (de dentro da pasta backend/, com o ambiente virtual ativo,
# na sua máquina local — não precisa rodar no Render):
#
#   1) Copie este arquivo para dentro da pasta backend/ do seu projeto
#      (precisa ficar junto de models.py e constants.py).
#
#   2) No painel do Postgres no Render, copie a "External Database URL"
#      (aqui é a EXTERNAL, não a Internal — porque este script roda na sua
#      máquina, fora da rede do Render).
#
#   3) Rode:
#      python migrar_para_postgres.py "postgresql://usuario:senha@host/banco"
#
#      (ou defina a variável de ambiente DATABASE_URL_DESTINO com essa URL
#      e rode só "python migrar_para_postgres.py")
#
# O script NÃO apaga nada que já exista no Postgres — ele pula qualquer
# linha cujo ID já esteja lá. É seguro rodar mais de uma vez.

import sys
import os

from sqlalchemy import create_engine, insert
from sqlalchemy.orm import sessionmaker

# Garante que ele acha models.py mesmo se você rodar de outra pasta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from models import Base  # usa a MESMA estrutura de tabelas do seu projeto


def main():
    origem_url = "sqlite:///banco.db"

    destino_url = None
    if len(sys.argv) > 1:
        destino_url = sys.argv[1]
    else:
        destino_url = os.getenv("DATABASE_URL_DESTINO")

    if not destino_url:
        print("ERRO: informe a URL do Postgres de destino.")
        print('Uso: python migrar_para_postgres.py "postgresql://usuario:senha@host/banco"')
        sys.exit(1)

    if destino_url.startswith("postgres://"):
        # SQLAlchemy exige o prefixo "postgresql://"
        destino_url = destino_url.replace("postgres://", "postgresql://", 1)

    print(f"Origem : {origem_url}")
    print(f"Destino: {destino_url.split('@')[-1]}  (host oculto o usuário/senha no print)")

    origem_engine = create_engine(origem_url, connect_args={"check_same_thread": False})
    destino_engine = create_engine(destino_url)

    # Garante que todas as tabelas existem no destino
    Base.metadata.create_all(bind=destino_engine)

    OrigemSession = sessionmaker(bind=origem_engine)
    DestinoSession = sessionmaker(bind=destino_engine)

    origem_session = OrigemSession()
    destino_session = DestinoSession()

    total_geral = 0

    try:
        # sorted_tables já respeita a ordem certa por causa das chaves
        # estrangeiras (ex.: usuarios antes de clientes, clientes antes de
        # reservas, etc.)
        for tabela in Base.metadata.sorted_tables:
            linhas = origem_session.execute(tabela.select()).mappings().all()

            if not linhas:
                print(f"  {tabela.name}: vazio, pulando.")
                continue

            inseridas = 0
            for linha in linhas:
                dados = dict(linha)
                pk_cols = [c.name for c in tabela.primary_key.columns]

                # pula se já existir uma linha com essa mesma PK no destino
                if pk_cols:
                    filtro = {pk: dados[pk] for pk in pk_cols if pk in dados}
                    condicoes = [tabela.c[k] == v for k, v in filtro.items()]
                    ja_existe = destino_session.query(tabela).filter(*condicoes).first()
                    if ja_existe:
                        continue

                destino_session.execute(insert(tabela).values(**dados))
                inseridas += 1

            destino_session.commit()
            total_geral += inseridas
            print(f"  {tabela.name}: {inseridas} linha(s) inserida(s) (de {len(linhas)} no total).")

        # Ajusta as sequências do Postgres (senão o próximo INSERT sem ID
        # explícito pode colidir com os IDs que acabaram de ser copiados)
        if destino_url.startswith("postgresql"):
            print("Ajustando sequências (autoincrement) do Postgres...")
            for tabela in Base.metadata.sorted_tables:
                pk_cols = [c.name for c in tabela.primary_key.columns]
                if len(pk_cols) == 1:
                    pk = pk_cols[0]
                    destino_session.execute(
                        f"""
                        SELECT setval(
                            pg_get_serial_sequence('{tabela.name}', '{pk}'),
                            COALESCE((SELECT MAX({pk}) FROM {tabela.name}), 1)
                        )
                        """
                    )
            destino_session.commit()

        print(f"\nConcluído! {total_geral} linha(s) copiada(s) no total.")

    finally:
        origem_session.close()
        destino_session.close()


if __name__ == "__main__":
    main()
