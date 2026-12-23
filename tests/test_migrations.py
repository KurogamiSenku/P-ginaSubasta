import os
import tempfile
import unittest
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    create_engine,
    inspect,
    false,
    select,
)

from app import create_app
from extensions import db


class MarketplaceMigrationTests(unittest.TestCase):
    def run_upgrade(self, database_path):
        database_uri = "sqlite:///" + database_path.replace("\\", "/")
        app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "migration-test",
                "SQLALCHEMY_DATABASE_URI": database_uri,
            }
        )
        return app, app.test_cli_runner().invoke(args=["db", "upgrade"])

    def test_migration_creates_a_new_marketplace_database(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = os.path.join(temp_dir, "new.sqlite")
            app, result = self.run_upgrade(database_path)
            try:
                self.assertEqual(result.exit_code, 0, f"{result.output}\n{result.exception!r}")
                engine = create_engine(
                    "sqlite:///" + database_path.replace("\\", "/")
                )
                tables = set(inspect(engine).get_table_names())
                vehicle_columns = {
                    column["name"]
                    for column in inspect(engine).get_columns("vehicles")
                }
                user_columns = {
                    column["name"]
                    for column in inspect(engine).get_columns("users")
                }
                engine.dispose()

                self.assertTrue({"users", "vehicles", "bids"}.issubset(tables))
                self.assertTrue(
                    {
                        "seller_id", "minimum_increment", "review_status",
                        "vin", "lot_number", "auction_starts_at", "currency",
                    }.issubset(
                        vehicle_columns
                    )
                )
                self.assertIn("role", user_columns)
            finally:
                with app.app_context():
                    db.engine.dispose()

    def test_migration_preserves_the_initial_vehicle_table(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = os.path.join(temp_dir, "legacy.sqlite")
            database_uri = "sqlite:///" + database_path.replace("\\", "/")
            engine = create_engine(database_uri)
            legacy_metadata = MetaData()
            vehicles = Table(
                "vehicles",
                legacy_metadata,
                Column("id", Integer, primary_key=True),
                Column("title", String(160), nullable=False),
                Column("make", String(80), nullable=False),
                Column("model", String(100), nullable=False),
                Column("year", Integer, nullable=False),
                Column("mileage", Integer, nullable=False),
                Column("current_bid", Numeric(12, 2), nullable=False),
                Column("location", String(120), nullable=False),
                Column("image_url", String),
                Column("status", String(16), nullable=False),
                Column("auction_ends_at", DateTime),
                CheckConstraint("year >= 1886", name="ck_vehicle_year"),
                CheckConstraint("mileage >= 0", name="ck_vehicle_mileage"),
                CheckConstraint("current_bid >= 0", name="ck_vehicle_current_bid"),
                CheckConstraint(
                    "status IN ('active', 'sold', 'draft')",
                    name="ck_vehicle_status",
                ),
            )
            legacy_metadata.create_all(engine)
            with engine.begin() as connection:
                connection.execute(
                    vehicles.insert().values(
                        id=7,
                        title="Existing vehicle",
                        make="Honda",
                        model="Civic",
                        year=2018,
                        mileage=42000,
                        current_bid=3500,
                        location="Miami, FL",
                        status="active",
                        auction_ends_at=datetime(2030, 1, 1),
                    )
                )
            engine.dispose()

            app, result = self.run_upgrade(database_path)
            try:
                self.assertEqual(result.exit_code, 0, f"{result.output}\n{result.exception!r}")
                engine = create_engine(database_uri)
                with engine.connect() as connection:
                    migrated_vehicle = connection.execute(
                        select(vehicles.c.id, vehicles.c.title, vehicles.c.status)
                    ).one()
                    review_status = connection.exec_driver_sql(
                        "SELECT review_status FROM vehicles WHERE id = 7"
                    ).scalar_one()
                engine.dispose()

                self.assertEqual(migrated_vehicle.title, "Existing vehicle")
                self.assertEqual(migrated_vehicle.status, "activa")
                self.assertEqual(review_status, "approved")
            finally:
                with app.app_context():
                    db.engine.dispose()

    def test_migration_backfills_persisted_roles_from_legacy_is_admin(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = os.path.join(temp_dir, "roles.sqlite")
            database_uri = "sqlite:///" + database_path.replace("\\", "/")
            engine = create_engine(database_uri)
            metadata = MetaData()
            users = Table(
                "users",
                metadata,
                Column("id", Integer, primary_key=True),
                Column("name", String(120), nullable=False),
                Column("email", String(254), nullable=False),
                Column("password_hash", String(256), nullable=False),
                Column("is_admin", Boolean(), nullable=False, server_default=false()),
                Column("created_at", DateTime(timezone=True), nullable=False),
            )
            metadata.create_all(engine)
            with engine.begin() as connection:
                connection.execute(
                    users.insert(),
                    [
                        {"id": 1, "name": "Legacy admin", "email": "admin@example.com", "password_hash": "hash", "is_admin": True, "created_at": datetime(2024, 1, 1)},
                        {"id": 2, "name": "Legacy client", "email": "client@example.com", "password_hash": "hash", "is_admin": False, "created_at": datetime(2024, 1, 1)},
                    ],
                )
            engine.dispose()

            app, result = self.run_upgrade(database_path)
            try:
                self.assertEqual(result.exit_code, 0, result.output)
                engine = create_engine(database_uri)
                with engine.connect() as connection:
                    roles = connection.exec_driver_sql(
                        "SELECT email, role FROM users ORDER BY id"
                    ).all()
                engine.dispose()
                self.assertEqual(
                    roles,
                    [("admin@example.com", "admin"), ("client@example.com", "client")],
                )
            finally:
                with app.app_context():
                    db.engine.dispose()


if __name__ == "__main__":
    unittest.main()
