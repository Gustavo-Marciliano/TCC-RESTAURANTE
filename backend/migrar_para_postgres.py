"""
Migra os dados do banco SQLite local (banco.db)
para um banco PostgreSQL.

IMPORTANTE:

Este script deve ser executado no computador local.

Ele NÃO precisa ser executado no Render.

Exemplo:

python migrar_para_postgres.py "postgresql://usuario:senha@host/banco"
"""

import sys
import os

from sqlalchemy import create_engine, insert, text
from sqlalchemy.orm import sessionmaker

# Garante que o Python encontre os arquivos do projeto
sys.path.insert(
    0,
    os.path.dirname(os.path.abspath(__file__))
)

from models import Base


def main():

    # ========================================================
    # BANCO DE ORIGEM
    # ========================================================

    origem_url = "sqlite:///banco.db"

    # ========================================================
    # BANCO DE DESTINO
    # ========================================================

    destino_url = None

    # Primeiro tenta pegar a URL passada no comando
    if len(sys.argv) > 1:
        destino_url = sys.argv[1]

    # Se não passou no comando, tenta variável de ambiente
    else:
        destino_url = os.getenv("DATABASE_URL_DESTINO")

    if not destino_url:

        print()
        print("ERRO: URL do PostgreSQL não foi informada.")
        print()
        print("Execute assim:")
        print()
        print(
            'python migrar_para_postgres.py '
            '"postgresql://usuario:senha@host/banco"'
        )
        print()

        sys.exit(1)

    # Algumas URLs antigas usam postgres://
    # SQLAlchemy prefere postgresql://
    if destino_url.startswith("postgres://"):

        destino_url = destino_url.replace(
            "postgres://",
            "postgresql://",
            1
        )

    print()
    print("=" * 60)
    print("MIGRAÇÃO SQLite → PostgreSQL")
    print("=" * 60)

    print()
    print("Origem:")
    print("  banco.db")

    print()
    print("Destino:")

    # Não mostra usuário/senha no terminal
    if "@" in destino_url:
        print(
            "  PostgreSQL:",
            destino_url.split("@")[-1]
        )
    else:
        print("  PostgreSQL")

    print()

    # ========================================================
    # CRIA OS ENGINES
    # ========================================================

    origem_engine = create_engine(
        origem_url,
        connect_args={
            "check_same_thread": False
        }
    )

    destino_engine = create_engine(
        destino_url,
        pool_pre_ping=True
    )

    # ========================================================
    # TESTA A CONEXÃO
    # ========================================================

    print("Testando conexão com PostgreSQL...")

    try:

        with destino_engine.connect() as conexao:

            conexao.execute(
                text("SELECT 1")
            )

        print("✓ PostgreSQL conectado com sucesso!")

    except Exception as erro:

        print()
        print("ERRO AO CONECTAR AO POSTGRESQL:")
        print()
        print(erro)
        print()

        sys.exit(1)

    # ========================================================
    # CRIA AS TABELAS
    # ========================================================

    print()
    print("Verificando tabelas...")

    Base.metadata.create_all(
        bind=destino_engine
    )

    print("✓ Tabelas verificadas/criadas.")

    # ========================================================
    # SESSÕES
    # ========================================================

    OrigemSession = sessionmaker(
        bind=origem_engine
    )

    DestinoSession = sessionmaker(
        bind=destino_engine
    )

    origem_session = OrigemSession()
    destino_session = DestinoSession()

    total_geral = 0

    try:

        # ====================================================
        # PERCORRE TODAS AS TABELAS
        # ====================================================

        for tabela in Base.metadata.sorted_tables:

            print()
            print("-" * 60)
            print(f"Tabela: {tabela.name}")

            # Pega os registros do SQLite
            linhas = origem_session.execute(
                tabela.select()
            ).mappings().all()

            if not linhas:

                print("Nenhum registro.")
                continue

            print(
                f"Registros encontrados no SQLite: {len(linhas)}"
            )

            inseridas = 0
            ignoradas = 0

            # ================================================
            # COPIA CADA REGISTRO
            # ================================================

            for linha in linhas:

                dados = dict(linha)

                # Pega a chave primária
                pk_cols = [
                    coluna.name
                    for coluna in tabela.primary_key.columns
                ]

                if pk_cols:

                    filtro = {
                        pk: dados[pk]
                        for pk in pk_cols
                        if pk in dados
                    }

                    condicoes = [
                        tabela.c[chave] == valor
                        for chave, valor in filtro.items()
                    ]

                    # Verifica se já existe
                    ja_existe = (
                        destino_session
                        .query(tabela)
                        .filter(*condicoes)
                        .first()
                    )

                    if ja_existe:

                        ignoradas += 1

                        continue

                # Insere no PostgreSQL
                destino_session.execute(
                    insert(tabela).values(**dados)
                )

                inseridas += 1

            # Salva a tabela
            destino_session.commit()

            total_geral += inseridas

            print(
                f"✓ Inseridas: {inseridas}"
            )

            print(
                f"↳ Já existentes: {ignoradas}"
            )

    except Exception as erro:

        destino_session.rollback()

        print()
        print("=" * 60)
        print("ERRO DURANTE A MIGRAÇÃO")
        print("=" * 60)
        print()
        print(erro)
        print()

        raise

    finally:

        origem_session.close()
        destino_session.close()

    # ========================================================
    # CORRIGE SEQUÊNCIAS DO POSTGRES
    # ========================================================

    print()
    print("=" * 60)
    print("AJUSTANDO IDs/AUTOINCREMENT")
    print("=" * 60)

    with destino_engine.begin() as conexao:

        for tabela in Base.metadata.sorted_tables:

            pk_cols = [
                coluna.name
                for coluna in tabela.primary_key.columns
            ]

            # Só trata tabelas com uma PK
            if len(pk_cols) != 1:
                continue

            pk = pk_cols[0]

            try:

                conexao.execute(
                    text(
                        f"""
                        SELECT setval(
                            pg_get_serial_sequence(
                                '{tabela.name}',
                                '{pk}'
                            ),
                            COALESCE(
                                (
                                    SELECT MAX({pk})
                                    FROM {tabela.name}
                                ),
                                1
                            )
                        )
                        """
                    )
                )

                print(
                    f"✓ Sequência ajustada: {tabela.name}"
                )

            except Exception as erro:

                # Algumas tabelas/IDs podem não possuir sequência
                print(
                    f"↳ Sequência não ajustada em "
                    f"{tabela.name}: {erro}"
                )

    # ========================================================
    # FINAL
    # ========================================================

    print()
    print("=" * 60)
    print("MIGRAÇÃO CONCLUÍDA")
    print("=" * 60)

    print()
    print(
        f"Total de registros inseridos: {total_geral}"
    )

    print()
    print(
        "Agora o PostgreSQL possui os dados que estavam "
        "no banco.db."
    )

    print()


if __name__ == "__main__":
    main()