"""provisão sem invoice a partir de outro processo

Revision ID: b5d1f8a3c2e7
Revises: a3c7e9b1d5f2
Create Date: 2026-11-10 09:00:00

Esquema: importacao.origem_id (opcional, referência ao processo usado como base). Preenchido
quando o PCM cria uma provisão sem invoice copiando os dados de um processo existente.
Sem dados a migrar.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b5d1f8a3c2e7"
down_revision: str | Sequence[str] | None = "a3c7e9b1d5f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("importacao", sa.Column("origem_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "importacao_origem_id_fkey", "importacao", "importacao", ["origem_id"], ["id"]
    )


def downgrade() -> None:
    op.drop_constraint("importacao_origem_id_fkey", "importacao", type_="foreignkey")
    op.drop_column("importacao", "origem_id")
