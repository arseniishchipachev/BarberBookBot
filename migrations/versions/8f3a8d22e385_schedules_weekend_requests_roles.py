"""schedules, weekend requests, roles

Revision ID: 8f3a8d22e385
Revises: 0001_initial
Create Date: 2026-10-17 21:34:40.256242

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8f3a8d22e385'
down_revision: Union[str, Sequence[str], None] = '0001_initial'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


appointment_status = sa.Enum(
    'CONFIRMED', 'CANCELED_BY_CLIENT', 'CANCELED_BY_BARBER', 'BLOCKED', 'COMPLETED',
    name='appointmentstatus',
)
user_role = sa.Enum('ADMIN', 'CLIENT', 'BARBER', name='userrole')


def upgrade() -> None:
    """Upgrade schema."""
    # Новые таблицы. Тип requeststatus создаётся автоматически вместе с таблицей.
    op.create_table('schedules',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('barber_id', sa.BigInteger(), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('start_time', sa.Time(), nullable=True),
    sa.Column('end_time', sa.Time(), nullable=True),
    sa.Column('is_working_day', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['barber_id'], ['barbers.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('barber_id', 'date')
    )
    op.create_table('weekend_requests',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('barber_id', sa.BigInteger(), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('reason_weekend', sa.String(length=128), nullable=True),
    sa.Column('request_status', sa.Enum('CONFIRMED', 'CANCELED', 'PENDING', name='requeststatus'), nullable=False),
    sa.ForeignKeyConstraint(['barber_id'], ['barbers.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )

    # Типы-перечисления для существующих таблиц нужно создать вручную:
    # alter_column и add_column сами их не создают.
    bind = op.get_bind()
    appointment_status.create(bind, checkfirst=True)
    user_role.create(bind, checkfirst=True)

    # appointments: user_id и service_id теперь необязательные
    # (например, для слотов, которые барбер заблокировал сам).
    op.alter_column('appointments', 'user_id',
               existing_type=sa.BIGINT(),
               nullable=True)
    op.alter_column('appointments', 'service_id',
               existing_type=sa.BIGINT(),
               nullable=True)

    # appointments.status: строка -> enum.
    # В старых записях лежит 'confirmed' маленькими буквами, а enum хранит
    # имена большими ('CONFIRMED'), поэтому переводим через upper().
    op.alter_column('appointments', 'status',
               existing_type=sa.VARCHAR(length=32),
               type_=appointment_status,
               existing_nullable=False,
               postgresql_using='upper(status)::appointmentstatus')

    # barbers.user_id: у существующих барберов Telegram-аккаунта ещё нет,
    # поэтому поле необязательное. Привязка появится, когда барбер зайдёт в бота.
    op.add_column('barbers', sa.Column('user_id', sa.BigInteger(), nullable=True))
    op.create_unique_constraint('barbers_user_id_key', 'barbers', ['user_id'])
    op.create_foreign_key('barbers_user_id_fkey', 'barbers', 'users', ['user_id'], ['id'], ondelete='CASCADE')

    # users.role: всем существующим пользователям ставим CLIENT.
    op.add_column('users', sa.Column('role', user_role, server_default='CLIENT', nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('users', 'role')
    op.drop_constraint('barbers_user_id_fkey', 'barbers', type_='foreignkey')
    op.drop_constraint('barbers_user_id_key', 'barbers', type_='unique')
    op.drop_column('barbers', 'user_id')
    op.alter_column('appointments', 'status',
               existing_type=appointment_status,
               type_=sa.VARCHAR(length=32),
               existing_nullable=False,
               postgresql_using='lower(status::text)')
    op.alter_column('appointments', 'service_id',
               existing_type=sa.BIGINT(),
               nullable=False)
    op.alter_column('appointments', 'user_id',
               existing_type=sa.BIGINT(),
               nullable=False)
    op.drop_table('weekend_requests')
    op.drop_table('schedules')

    bind = op.get_bind()
    user_role.drop(bind, checkfirst=True)
    appointment_status.drop(bind, checkfirst=True)
    sa.Enum(name='requeststatus').drop(bind, checkfirst=True)