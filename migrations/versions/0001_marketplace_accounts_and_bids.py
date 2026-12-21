"""Add user accounts, listing review, and auction bids.

The migration supports both new installations and databases initialized by the
earlier ``flask --app app init-db`` command.
"""

from alembic import op
import sqlalchemy as sa


revision = "0001_marketplace"
down_revision = None
branch_labels = None
depends_on = None


def _tables():
    return set(sa.inspect(op.get_bind()).get_table_names())


def _columns(table_name):
    return {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns(table_name)
    }


def upgrade():
    tables = _tables()
    if "users" not in tables:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("email", sa.String(length=254), nullable=False),
            sa.Column("password_hash", sa.String(length=256), nullable=False),
            sa.Column("is_admin", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)

    tables = _tables()
    if "vehicles" not in tables:
        op.create_table(
            "vehicles",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column("description", sa.Text(), nullable=False, server_default=""),
            sa.Column("make", sa.String(length=80), nullable=False),
            sa.Column("model", sa.String(length=100), nullable=False),
            sa.Column("year", sa.Integer(), nullable=False),
            sa.Column("mileage", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("current_bid", sa.Numeric(12, 2), nullable=False, server_default="0"),
            sa.Column(
                "minimum_increment",
                sa.Numeric(12, 2),
                nullable=False,
                server_default="25",
            ),
            sa.Column("location", sa.String(length=120), nullable=False),
            sa.Column("image_url", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=16), nullable=False, server_default="draft"),
            sa.Column(
                "review_status",
                sa.String(length=16),
                nullable=False,
                server_default="pending",
            ),
            sa.Column("auction_ends_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("seller_id", sa.Integer(), nullable=True),
            sa.CheckConstraint("year >= 1886", name="ck_vehicle_year"),
            sa.CheckConstraint("mileage >= 0", name="ck_vehicle_mileage"),
            sa.CheckConstraint("current_bid >= 0", name="ck_vehicle_current_bid"),
            sa.CheckConstraint(
                "minimum_increment > 0", name="ck_vehicle_minimum_increment"
            ),
            sa.CheckConstraint(
                "status IN ('active', 'sold', 'draft')",
                name="ck_vehicle_status",
            ),
            sa.ForeignKeyConstraint(["seller_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    else:
        existing = _columns("vehicles")
        existing_types = {
            column["name"]: column["type"]
            for column in sa.inspect(op.get_bind()).get_columns("vehicles")
        }
        additions = (
            (
                "description",
                sa.Column("description", sa.Text(), nullable=False, server_default=""),
            ),
            (
                "minimum_increment",
                sa.Column(
                    "minimum_increment",
                    sa.Numeric(12, 2),
                    nullable=False,
                    server_default="25",
                ),
            ),
            (
                "review_status",
                sa.Column(
                    "review_status",
                    sa.String(length=16),
                    nullable=False,
                    server_default="pending",
                ),
            ),
        )
        for name, column in additions:
            if name not in existing:
                op.add_column("vehicles", column)
        if "seller_id" not in existing or "minimum_increment" not in existing:
            if op.get_bind().dialect.name == "sqlite":
                with op.batch_alter_table(
                    "vehicles", recreate="always"
                ) as batch_op:
                    if "seller_id" not in existing:
                        batch_op.add_column(
                            sa.Column(
                                "seller_id",
                                sa.Integer(),
                                nullable=True,
                            )
                        )
                        batch_op.create_foreign_key(
                            "fk_vehicles_seller_id_users",
                            "users",
                            ["seller_id"],
                            ["id"],
                        )
                    if "minimum_increment" not in existing:
                        batch_op.create_check_constraint(
                            "ck_vehicle_minimum_increment",
                            "minimum_increment > 0",
                        )
            else:
                if "seller_id" not in existing:
                    op.add_column(
                        "vehicles",
                        sa.Column("seller_id", sa.Integer(), nullable=True),
                    )
                    op.create_foreign_key(
                        "fk_vehicles_seller_id_users",
                        "vehicles",
                        "users",
                        ["seller_id"],
                        ["id"],
                    )
                if "minimum_increment" not in existing:
                    op.create_check_constraint(
                        "ck_vehicle_minimum_increment",
                        "vehicles",
                        "minimum_increment > 0",
                    )
        op.execute(
            sa.text(
                "UPDATE vehicles SET review_status = CASE "
                "WHEN status = 'active' THEN 'approved' ELSE 'pending' END"
            )
        )
        end_time_type = existing_types.get("auction_ends_at")
        if (
            end_time_type is not None
            and not getattr(end_time_type, "timezone", False)
            and op.get_bind().dialect.name == "postgresql"
        ):
            op.alter_column(
                "vehicles",
                "auction_ends_at",
                type_=sa.DateTime(timezone=True),
                postgresql_using="auction_ends_at AT TIME ZONE 'UTC'",
            )

    if "bids" not in _tables():
        op.create_table(
            "bids",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("amount", sa.Numeric(12, 2), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.Column("vehicle_id", sa.Integer(), nullable=False),
            sa.Column("bidder_id", sa.Integer(), nullable=False),
            sa.CheckConstraint("amount > 0", name="ck_bid_amount"),
            sa.ForeignKeyConstraint(["bidder_id"], ["users.id"]),
            sa.ForeignKeyConstraint(
                ["vehicle_id"], ["vehicles.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_bids_vehicle_id", "bids", ["vehicle_id"], unique=False)
        op.create_index("ix_bids_bidder_id", "bids", ["bidder_id"], unique=False)


def downgrade():
    if "bids" in _tables():
        op.drop_index("ix_bids_bidder_id", table_name="bids")
        op.drop_index("ix_bids_vehicle_id", table_name="bids")
        op.drop_table("bids")

    if "vehicles" in _tables():
        existing = _columns("vehicles")
        if "seller_id" in existing:
            if op.get_bind().dialect.name == "sqlite":
                with op.batch_alter_table(
                    "vehicles", recreate="always"
                ) as batch_op:
                    batch_op.drop_column("seller_id")
                    if "minimum_increment" in existing:
                        batch_op.drop_constraint(
                            "ck_vehicle_minimum_increment", type_="check"
                        )
                        batch_op.drop_column("minimum_increment")
                    if "review_status" in existing:
                        batch_op.drop_column("review_status")
                    if "description" in existing:
                        batch_op.drop_column("description")
            else:
                op.drop_constraint(
                    "fk_vehicles_seller_id_users", "vehicles", type_="foreignkey"
                )
                op.drop_column("vehicles", "seller_id")
                if "minimum_increment" in existing:
                    op.drop_constraint(
                        "ck_vehicle_minimum_increment", "vehicles", type_="check"
                    )
                    op.drop_column("vehicles", "minimum_increment")
                if "review_status" in existing:
                    op.drop_column("vehicles", "review_status")
                if "description" in existing:
                    op.drop_column("vehicles", "description")
        else:
            if "minimum_increment" in existing:
                op.drop_column("vehicles", "minimum_increment")
            if "review_status" in existing:
                op.drop_column("vehicles", "review_status")
            if "description" in existing:
                op.drop_column("vehicles", "description")

    if "users" in _tables():
        op.drop_index("ix_users_email", table_name="users")
        op.drop_table("users")
