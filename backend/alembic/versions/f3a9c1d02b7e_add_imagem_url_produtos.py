"""Add imagem_url to produtos

Revision ID: f3a9c1d02b7e
Revises: 82fd6aa01f4e
Create Date: 2026-09-09 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f3a9c1d02b7e'
down_revision: Union[str, Sequence[str], None] = '82fd6aa01f4e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('produtos', sa.Column('imagem_url', sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column('produtos', 'imagem_url')
