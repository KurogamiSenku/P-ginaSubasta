import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app import create_app
from extensions import db
from models import Bid, User, Vehicle


class MarketplaceTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "WTF_CSRF_ENABLED": False,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SECRET_KEY": "test-secret",
            }
        )
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def create_user(self, email, *, is_admin=False):
        user = User(name=email.split("@")[0], email=email, is_admin=is_admin)
        user.set_password("a-long-test-password")
        db.session.add(user)
        db.session.commit()
        return user

    def login_as(self, user):
        with self.client.session_transaction() as browser_session:
            browser_session["user_id"] = user.id

    def create_vehicle(
        self,
        seller=None,
        *,
        status="active",
        review_status="approved",
        current_bid=Decimal("3500"),
        minimum_increment=Decimal("25"),
        auction_ends_at=None,
    ):
        vehicle = Vehicle(
            title="Honda Civic LX",
            description="Vehículo de prueba",
            make="Honda",
            model="Civic",
            year=2018,
            mileage=42000,
            current_bid=current_bid,
            minimum_increment=minimum_increment,
            location="Miami, FL",
            status=status,
            review_status=review_status,
            auction_ends_at=auction_ends_at,
            seller=seller,
        )
        db.session.add(vehicle)
        db.session.commit()
        return vehicle

    def test_inventory_shows_only_approved_active_vehicles(self):
        self.create_vehicle()
        self.create_vehicle(
            status="draft",
            review_status="pending",
        )

        response = self.client.get("/vehiculos")
        page = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("Honda Civic LX", page)
        self.assertEqual(page.count("Honda Civic LX"), 1)

    def test_inventory_search_matches_location(self):
        self.create_vehicle()

        response = self.client.get("/vehiculos?q=Miami")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Honda Civic LX", response.get_data(as_text=True))

    def test_inventory_search_shows_empty_state(self):
        response = self.client.get("/vehiculos?q=does-not-exist")

        self.assertEqual(response.status_code, 200)
        self.assertIn("No encontramos resultados", response.get_data(as_text=True))

    def test_registration_creates_non_admin_account_with_both_capabilities(self):
        response = self.client.post(
            "/registro",
            data={
                "name": "New Member",
                "email": "new@example.com",
                "password": "a-very-long-password",
            },
        )

        user = User.query.filter_by(email="new@example.com").one()
        self.assertEqual(response.status_code, 302)
        self.assertFalse(user.is_admin)
        self.assertTrue(user.check_password("a-very-long-password"))
        with self.client.session_transaction() as browser_session:
            self.assertEqual(browser_session["user_id"], user.id)

    def test_login_redirect_does_not_allow_external_next_url(self):
        self.create_user("member@example.com")

        response = self.client.post(
            "/iniciar-sesion?next=https://example.com",
            data={
                "email": "member@example.com",
                "password": "a-long-test-password",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/cuenta")

    def test_registration_cannot_create_admin_and_requires_long_password(self):
        response = self.client.post(
            "/registro",
            data={
                "name": "New Member",
                "email": "new@example.com",
                "password": "short",
                "is_admin": "true",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(User.query.filter_by(email="new@example.com").first())

    def test_account_pages_require_login(self):
        response = self.client.get("/cuenta")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/iniciar-sesion", response.headers["Location"])

    def test_authentication_and_marketplace_pages_render(self):
        user = self.create_user("member@example.com")
        vehicle = self.create_vehicle(
            user,
            auction_ends_at=datetime.now(timezone.utc) + timedelta(days=1),
        )
        self.login_as(user)

        for path in (
            "/cuenta",
            "/vender/vehiculos/nuevo",
            f"/vehiculos/{vehicle.id}",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

        admin_user = self.create_user("admin@example.com", is_admin=True)
        self.login_as(admin_user)
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_csrf_protects_public_post_routes(self):
        app = create_app(
            {
                "SECRET_KEY": "csrf-test-secret",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            }
        )

        response = app.test_client().post(
            "/registro",
            data={
                "name": "New Member",
                "email": "new@example.com",
                "password": "a-very-long-password",
            },
        )

        self.assertEqual(response.status_code, 400)

    def test_seller_listing_waits_for_admin_approval(self):
        seller = self.create_user("seller@example.com")
        self.login_as(seller)
        end_time = (datetime.now(timezone.utc) + timedelta(days=2)).strftime(
            "%Y-%m-%dT%H:%M"
        )

        response = self.client.post(
            "/vender/vehiculos/nuevo",
            data={
                "title": "Ford Mustang",
                "make": "Ford",
                "model": "Mustang",
                "year": "2021",
                "mileage": "12000",
                "location": "Dallas, TX",
                "opening_bid": "5000",
                "minimum_increment": "100",
                "auction_ends_at": end_time,
                "description": "En buenas condiciones.",
            },
        )

        vehicle = Vehicle.query.filter_by(title="Ford Mustang").one()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(vehicle.review_status, "pending")
        self.assertEqual(vehicle.status, "draft")
        self.assertEqual(vehicle.seller_id, seller.id)
        public_response = self.client.get("/vehiculos")
        self.assertNotIn("Ford Mustang", public_response.get_data(as_text=True))

    def test_admin_can_approve_pending_listing_but_buyer_cannot(self):
        buyer = self.create_user("buyer@example.com")
        vehicle = self.create_vehicle(
            status="draft",
            review_status="pending",
            auction_ends_at=datetime.now(timezone.utc) + timedelta(days=1),
        )
        self.login_as(buyer)

        denied = self.client.post(f"/admin/vehiculos/{vehicle.id}/aprobar")
        self.assertEqual(denied.status_code, 403)

        admin_user = self.create_user("admin@example.com", is_admin=True)
        self.login_as(admin_user)
        approved = self.client.post(f"/admin/vehiculos/{vehicle.id}/aprobar")

        self.assertEqual(approved.status_code, 302)
        self.assertEqual(vehicle.review_status, "approved")
        self.assertEqual(vehicle.status, "active")

    def test_buyer_can_offer_the_configured_minimum_increment(self):
        seller = self.create_user("seller@example.com")
        buyer = self.create_user("buyer@example.com")
        vehicle = self.create_vehicle(
            seller,
            current_bid=Decimal("3500"),
            minimum_increment=Decimal("75"),
            auction_ends_at=datetime.now(timezone.utc) + timedelta(days=1),
        )
        self.login_as(buyer)

        response = self.client.post(
            f"/vehiculos/{vehicle.id}/ofertas",
            data={"amount": "3575.00"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(vehicle.current_bid, Decimal("3575.00"))
        bid = Bid.query.filter_by(vehicle_id=vehicle.id).one()
        self.assertEqual(bid.bidder_id, buyer.id)

    def test_offer_below_minimum_increment_is_rejected(self):
        buyer = self.create_user("buyer@example.com")
        vehicle = self.create_vehicle(
            current_bid=Decimal("3500"),
            minimum_increment=Decimal("75"),
            auction_ends_at=datetime.now(timezone.utc) + timedelta(days=1),
        )
        self.login_as(buyer)

        response = self.client.post(
            f"/vehiculos/{vehicle.id}/ofertas",
            data={"amount": "3574.99"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(vehicle.current_bid, Decimal("3500"))
        self.assertEqual(Bid.query.count(), 0)

    def test_seller_cannot_bid_on_own_auction(self):
        seller = self.create_user("seller@example.com")
        vehicle = self.create_vehicle(
            seller,
            auction_ends_at=datetime.now(timezone.utc) + timedelta(days=1),
        )
        self.login_as(seller)

        self.client.post(
            f"/vehiculos/{vehicle.id}/ofertas",
            data={"amount": "3525"},
        )

        self.assertEqual(vehicle.current_bid, Decimal("3500"))
        self.assertEqual(Bid.query.count(), 0)

    def test_expired_auction_rejects_offers(self):
        buyer = self.create_user("buyer@example.com")
        vehicle = self.create_vehicle(
            auction_ends_at=datetime.now(timezone.utc) - timedelta(minutes=1)
        )
        self.login_as(buyer)

        self.client.post(
            f"/vehiculos/{vehicle.id}/ofertas",
            data={"amount": "3525"},
        )

        self.assertEqual(vehicle.current_bid, Decimal("3500"))
        self.assertEqual(Bid.query.count(), 0)

    def test_create_admin_cli_creates_admin_user(self):
        result = self.app.test_cli_runner().invoke(
            args=["create-admin"],
            input="admin@example.com\nSite Admin\nan-extra-long-admin-password\nan-extra-long-admin-password\n",
        )

        self.assertEqual(result.exit_code, 0, result.output)
        user = User.query.filter_by(email="admin@example.com").one()
        self.assertTrue(user.is_admin)
        self.assertTrue(user.check_password("an-extra-long-admin-password"))


if __name__ == "__main__":
    unittest.main()
