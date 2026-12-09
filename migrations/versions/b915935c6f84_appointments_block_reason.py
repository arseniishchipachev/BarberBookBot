"""appointments: block reason

Revision ID: b915935c6f84
Revises: 7d9d547f326b
Create Date: 2026-10-19 21:34:27.598195

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b915935c6f84'
down_revision: Union[str, Sequence[str], None] = '7d9d547f326b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


block_reason = sa.Enum('CLIENT', 'TECH', 'BREAK', name='blockreason')


def upgrade() -> None:
    """Upgrade schema."""
    block_reason.create(op.get_bind(), checkfirst=True)
    op.add_column('appointments', sa.Column('block_reason', block_reason, nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('appointments', 'block_reason')
    block_reason.drop(op.get_bind(), checkfirst=True)