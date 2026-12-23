"""Add fixed prices, fuel type, favorites and purchase fees."""

from alembic import op
import sqlalchemy as sa


revision = "0006_buy_now_and_favorites"
down_revision = "0005_contact_requests"
branch_labels = None
depends_on = None

KIND = "ck_contact_request_kind"


def upgrade():
    with op.batch_alter_table("vehicles") as batch_op:
        batch_op.add_column(sa.Column("fuel_type", sa.String(length=30), nullable=True))
        batch_op.add_column(sa.Column("buy_now_price", sa.Numeric(12, 2), nullable=True))
        batch_op.create_check_constraint(
            "ck_vehicle_buy_now_price", "buy_now_price IS NULL OR buy_now_price > 0"
        )
    with op.batch_alter_table("contact_requests") as batch_op:
        batch_op.drop_constraint(KIND, type_="check")
        batch_op.create_check_constraint(KIND, "kind IN ('venta', 'consulta', 'compra')")
    with op.batch_alter_table("admin_settings") as batch_op:
        batch_op.add_column(sa.Column("fee_percent", sa.Numeric(5, 2), nullable=True))
        batch_op.add_column(sa.Column("fee_fixed", sa.Numeric(12, 2), nullable=True))
    op.create_table(
        "favorites",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("vehicle_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "vehicle_id", name="uq_favorite_user_vehicle"),
    )
    op.create_index("ix_favorites_vehicle_id", "favorites", ["vehicle_id"])


def downgrade():
    op.drop_table("favorites")
    with op.batch_alter_table("admin_settings") as batch_op:
        batch_op.drop_column("fee_fixed")
        batch_op.drop_column("fee_percent")
    op.execute("UPDATE contact_requests SET kind = 'consulta' WHERE kind = 'compra'")
    with op.batch_alter_table("contact_requests") as batch_op:
        batch_op.drop_constraint(KIND, type_="check")
        batch_op.create_check_constraint(KIND, "kind IN ('venta', 'consulta')")
    with op.batch_alter_table("vehicles") as batch_op:
        batch_op.drop_constraint("ck_vehicle_buy_now_price", type_="check")
        batch_op.drop_column("buy_now_price")
        batch_op.drop_column("fuel_type")
