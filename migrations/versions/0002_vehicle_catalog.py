"""Add structured catalog details to vehicle listings.

Revision ID: 0002_vehicle_catalog
Revises: 0001_marketplace
"""

from alembic import op
import sqlalchemy as sa


revision = "0002_vehicle_catalog"
down_revision = "0001_marketplace"
branch_labels = None
depends_on = None


def upgrade():
    columns = (
        sa.Column("vin", sa.String(length=17), nullable=True),
        sa.Column("lot_number", sa.String(length=64), nullable=True),
        sa.Column("vehicle_type", sa.String(length=40), nullable=True),
        sa.Column("body_style", sa.String(length=40), nullable=True),
        sa.Column("primary_damage", sa.String(length=60), nullable=True),
        sa.Column("damage_notes", sa.Text(), nullable=True),
        sa.Column("condition_status", sa.String(length=30), nullable=True),
        sa.Column("title_status", sa.String(length=30), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("mileage_unit", sa.String(length=8), nullable=True),
        sa.Column("auction_starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    auction_window_check = (
        "auction_starts_at IS NULL OR auction_ends_at IS NULL "
        "OR auction_starts_at < auction_ends_at"
    )
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("vehicles", recreate="always") as batch_op:
            for column in columns:
                batch_op.add_column(column)
            batch_op.create_check_constraint(
                "ck_vehicle_auction_window", auction_window_check
            )
            batch_op.create_index("ix_vehicles_vin", ["vin"], unique=True)
            batch_op.create_index("ix_vehicles_lot_number", ["lot_number"])
            batch_op.create_index("ix_vehicles_created_at", ["created_at"])
    else:
        for column in columns:
            op.add_column("vehicles", column)
        op.create_check_constraint(
            "ck_vehicle_auction_window", "vehicles", auction_window_check
        )
        op.create_index("ix_vehicles_vin", "vehicles", ["vin"], unique=True)
        op.create_index("ix_vehicles_lot_number", "vehicles", ["lot_number"])
        op.create_index("ix_vehicles_created_at", "vehicles", ["created_at"])


def downgrade():
    bind = op.get_bind()
    is_sqlite = bind.dialect.name == "sqlite"

    op.drop_index("ix_vehicles_created_at", table_name="vehicles")
    op.drop_index("ix_vehicles_lot_number", table_name="vehicles")
    op.drop_index("ix_vehicles_vin", table_name="vehicles")
    if not is_sqlite:
        op.drop_constraint("ck_vehicle_auction_window", "vehicles", type_="check")
    op.drop_column("vehicles", "created_at")
    op.drop_column("vehicles", "auction_starts_at")
    op.drop_column("vehicles", "mileage_unit")
    op.drop_column("vehicles", "currency")
    op.drop_column("vehicles", "title_status")
    op.drop_column("vehicles", "condition_status")
    op.drop_column("vehicles", "damage_notes")
    op.drop_column("vehicles", "primary_damage")
    op.drop_column("vehicles", "body_style")
    op.drop_column("vehicles", "vehicle_type")
    op.drop_column("vehicles", "lot_number")
    op.drop_column("vehicles", "vin")
