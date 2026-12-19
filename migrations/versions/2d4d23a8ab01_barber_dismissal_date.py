"""Add the barber dismissal date."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '2d4d23a8ab01'
down_revision: Union[str, Sequence[str], None] = '91cd08e92778'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('barbers', sa.Column('dismissal_date', sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column('barbers', 'dismissal_date')
