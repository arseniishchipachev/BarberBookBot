"""Preserve appointment details when deleting a service."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '54fb197b826a'
down_revision: Union[str, Sequence[str], None] = '2d4d23a8ab01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('appointments', sa.Column('deleted_service_name', sa.String(128), nullable=True))
    op.add_column('appointments', sa.Column('deleted_service_price', sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column('appointments', 'deleted_service_price')
    op.drop_column('appointments', 'deleted_service_name')
