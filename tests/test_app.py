import unittest
from decimal import Decimal

from app import create_app
from extensions import db
from models import Vehicle


class VehicleListingTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            }
        )
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        db.session.add_all(
            [
                Vehicle(
                    title="Honda Civic LX",
                    make="Honda",
                    model="Civic",
                    year=2018,
                    mileage=42000,
                    current_bid=Decimal("3500"),
                    location="Miami, FL",
                    status="active",
                ),
                Vehicle(
                    title="Toyota Camry draft",
                    make="Toyota",
                    model="Camry",
                    year=2020,
                    mileage=10000,
                    current_bid=Decimal("0"),
                    location="Austin, TX",
                    status="draft",
                ),
            ]
        )
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def test_inventory_shows_only_active_vehicles(self):
        response = self.client.get("/vehiculos")
        page = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("Honda Civic LX", page)
        self.assertNotIn("Toyota Camry draft", page)

    def test_inventory_search_matches_location(self):
        response = self.client.get("/vehiculos?q=Miami")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Honda Civic LX", response.get_data(as_text=True))

    def test_inventory_search_shows_empty_state(self):
        response = self.client.get("/vehiculos?q=does-not-exist")

        self.assertEqual(response.status_code, 200)
        self.assertIn("No encontramos resultados", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
