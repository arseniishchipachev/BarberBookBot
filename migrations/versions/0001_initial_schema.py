"""initial schema: 5 существующих таблиц

Описывает базу в том виде, в каком её создал init_db.py через create_all:
users, barbers, category_services, services, appointments.

На существующей базе эту миграцию НЕ применяют, а помечают командой
`alembic stamp 0001_initial`. На новой пустой базе она создаёт эти таблицы.

Revision ID: 0001_initial
Revises:
Create Date: 2026-10-17
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), autoincrement=False, nullable=False),
        sa.Column("full_name", sa.String(length=128), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="users_pkey"),
    )

    op.create_table(
        "barbers",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("full_name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.String(length=256), nullable=True),
        sa.Column("phone", sa.String(length=32), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="barbers_pkey"),
        sa.UniqueConstraint("phone", name="barbers_phone_key"),
    )

    op.create_table(
        "category_services",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name_category", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="category_services_pkey"),
        sa.UniqueConstraint("name_category", name="category_services_name_category_key"),
    )

    op.create_table(
        "services",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("service_name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.String(length=256), nullable=True),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("category_services_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["category_services_id"],
            ["category_services.id"],
            name="services_category_services_id_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="services_pkey"),
        sa.UniqueConstraint("service_name", name="services_service_name_key"),
    )

    op.create_table(
        "appointments",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("barber_id", sa.BigInteger(), nullable=False),
        sa.Column("service_id", sa.BigInteger(), nullable=False),
        sa.Column("appointment_date", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["barber_id"], ["barbers.id"], name="appointments_barber_id_fkey"),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], name="appointments_service_id_fkey"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="appointments_user_id_fkey"),
        sa.PrimaryKeyConstraint("id", name="appointments_pkey"),
    )


def downgrade() -> None:
    op.drop_table("appointments")
    op.drop_table("services")
    op.drop_table("category_services")
    op.drop_table("barbers")
    op.drop_table("users")
