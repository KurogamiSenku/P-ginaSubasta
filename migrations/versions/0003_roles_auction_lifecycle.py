"""Add persisted account roles and the auction lifecycle.

Revision ID: 0003_roles_auction_lifecycle
Revises: 0002_vehicle_catalog
"""

from alembic import op
import sqlalchemy as sa


revision = "0003_roles_auction_lifecycle"
down_revision = "0002_vehicle_catalog"
branch_labels = None
depends_on = None


AUCTION_STATES = "'borrador', 'programada', 'activa', 'cerrada', 'cancelada'"


def _checks(table_name):
    return sa.inspect(op.get_bind()).get_check_constraints(table_name)


def upgrade():
    bind = op.get_bind()
    user_columns = {
        column["name"] for column in sa.inspect(bind).get_columns("users")
    }
    if "role" not in user_columns:
        role_column = sa.Column(
            "role", sa.String(length=16), nullable=False, server_default="client"
        )
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("users", recreate="always") as batch_op:
                batch_op.add_column(role_column)
                batch_op.create_check_constraint(
                    "ck_user_role", "role IN ('admin', 'client')"
                )
        else:
            op.add_column("users", role_column)
            op.create_check_constraint(
                "ck_user_role", "users", "role IN ('admin', 'client')"
            )

    op.execute(
        sa.text(
            "UPDATE users SET role = CASE WHEN is_admin THEN 'admin' ELSE 'client' END"
        )
    )

    status_checks = [
        check
        for check in _checks("vehicles")
        if "status" in (check.get("sqltext") or "").lower()
        and any(
            value in (check.get("sqltext") or "").lower()
            for value in ("active", "sold", "draft")
        )
    ]
    if bind.dialect.name == "sqlite":
        if status_checks:
            with op.batch_alter_table("vehicles", recreate="always") as batch_op:
                for check in status_checks:
                    batch_op.drop_constraint(check["name"], type_="check")
    else:
        for check in status_checks:
            op.drop_constraint(check["name"], "vehicles", type_="check")

    op.execute(
        sa.text(
            "UPDATE vehicles SET status = CASE "
            "WHEN status = 'draft' THEN 'borrador' "
            "WHEN status = 'sold' THEN 'cerrada' "
            "WHEN status = 'active' AND auction_ends_at IS NULL THEN 'borrador' "
            "WHEN status = 'active' AND auction_ends_at <= CURRENT_TIMESTAMP THEN 'cerrada' "
            "WHEN status = 'active' AND auction_starts_at > CURRENT_TIMESTAMP THEN 'programada' "
            "WHEN status = 'active' THEN 'activa' ELSE status END"
        )
    )
    op.execute(
        sa.text(
            "UPDATE vehicles SET auction_starts_at = created_at "
            "WHERE status = 'activa' AND auction_starts_at IS NULL"
        )
    )

    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("vehicles", recreate="always") as batch_op:
            batch_op.create_check_constraint(
                "ck_vehicle_status", f"status IN ({AUCTION_STATES})"
            )
    else:
        op.create_check_constraint(
            "ck_vehicle_status", "vehicles", f"status IN ({AUCTION_STATES})"
        )


def downgrade():
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("vehicles", recreate="always") as batch_op:
            batch_op.drop_constraint("ck_vehicle_status", type_="check")
    else:
        op.drop_constraint("ck_vehicle_status", "vehicles", type_="check")

    op.execute(
        sa.text(
            "UPDATE vehicles SET status = CASE "
            "WHEN status = 'borrador' OR status = 'programada' OR status = 'cancelada' THEN 'draft' "
            "WHEN status = 'activa' THEN 'active' "
            "WHEN status = 'cerrada' THEN 'sold' ELSE status END"
        )
    )
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("vehicles", recreate="always") as batch_op:
            batch_op.create_check_constraint(
                "ck_vehicle_status", "status IN ('active', 'sold', 'draft')"
            )
    else:
        op.create_check_constraint(
            "ck_vehicle_status",
            "vehicles",
            "status IN ('active', 'sold', 'draft')",
        )

    user_columns = {
        column["name"] for column in sa.inspect(bind).get_columns("users")
    }
    if "role" in user_columns:
        user_checks = {check["name"] for check in _checks("users")}
        if "ck_user_role" in user_checks:
            if bind.dialect.name == "sqlite":
                with op.batch_alter_table("users", recreate="always") as batch_op:
                    batch_op.drop_constraint("ck_user_role", type_="check")
                    batch_op.drop_column("role")
            else:
                op.drop_constraint("ck_user_role", "users", type_="check")
                op.drop_column("users", "role")
        else:
            op.drop_column("users", "role")
