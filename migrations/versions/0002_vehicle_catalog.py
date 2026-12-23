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
    bind = op.get_bind()
    is_sqlite = bind.dialect.name == "sqlite"

    op.add_column("vehicles", sa.Column("vin", sa.String(length=17), nullable=True))
    op.add_column(
        "vehicles", sa.Column("lot_number", sa.String(length=64), nullable=True)
    )
    op.add_column(
        "vehicles", sa.Column("vehicle_type", sa.String(length=40), nullable=True)
    )
    op.add_column(
        "vehicles", sa.Column("body_style", sa.String(length=40), nullable=True)
    )
    op.add_column(
        "vehicles", sa.Column("primary_damage", sa.String(length=60), nullable=True)
    )
    op.add_column("vehicles", sa.Column("damage_notes", sa.Text(), nullable=True))
    op.add_column(
        "vehicles", sa.Column("condition_status", sa.String(length=30), nullable=True)
    )
    op.add_column(
        "vehicles", sa.Column("title_status", sa.String(length=30), nullable=True)
    )
    op.add_column(
        "vehicles", sa.Column("currency", sa.String(length=3), nullable=True)
    )
    op.add_column(
        "vehicles", sa.Column("mileage_unit", sa.String(length=8), nullable=True)
    )
    op.add_column(
        "vehicles",
        sa.Column(
            "auction_starts_at", sa.DateTime(timezone=True), nullable=True
        ),
    )
    if is_sqlite:
        op.add_column(
            "vehicles",
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.execute(
            sa.text(
                "UPDATE vehicles SET created_at = CURRENT_TIMESTAMP "
                "WHERE created_at IS NULL"
            )
        )
    else:
        op.add_column(
            "vehicles",
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
    if not is_sqlite:
        op.create_check_constraint(
            "ck_vehicle_auction_window",
            "vehicles",
            "auction_starts_at IS NULL OR auction_ends_at IS NULL "
            "OR auction_starts_at < auction_ends_at",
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
