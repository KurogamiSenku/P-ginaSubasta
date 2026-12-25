import tempfile
import unittest
from io import BytesIO
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from smtplib import SMTPAuthenticationError, SMTPNotSupportedError, SMTPServerDisconnected
from unittest.mock import patch

from app import create_app
from extensions import db
from models import AdminSettings, Bid, ContactRequest, Favorite, User, Vehicle, VehicleImage


class MarketplaceRoleTests(unittest.TestCase):
    def setUp(self):
        self.uploads = tempfile.TemporaryDirectory()
        self.addCleanup(self.uploads.cleanup)
        self.app = create_app(
            {
                "TESTING": True,
                "WTF_CSRF_ENABLED": False,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SECRET_KEY": "test-secret",
                "UPLOAD_FOLDER": self.uploads.name,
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

    def create_user(self, email, role="client"):
        user = User(
            name=email.split("@")[0], role=role, is_admin=(role == "admin"), email=email
        )
        user.set_password("a-long-test-password")
        db.session.add(user)
        db.session.commit()
        return user

    def login_as(self, user):
        with self.client.session_transaction() as browser_session:
            browser_session["user_id"] = user.id

    def create_vehicle(
        self,
        *,
        status="activa",
        starts_at=None,
        ends_at=None,
        current_bid=Decimal("3500"),
        minimum_increment=Decimal("75"),
        vin=None,
        lot_number="LOT-1001",
        title="Honda Civic LX",
    ):
        now = datetime.now(timezone.utc)
        vehicle = Vehicle(
            title=title,
            description="Vehículo de prueba",
            make="Honda",
            model="Civic",
            vin=vin,
            lot_number=lot_number,
            vehicle_type="Automóvil",
            body_style="Sedán",
            year=2018,
            mileage=42000,
            mileage_unit="mi",
            current_bid=current_bid,
            minimum_increment=minimum_increment,
            currency="USD",
            location="Miami, FL",
            status=status,
            review_status="approved",
            auction_starts_at=starts_at or now - timedelta(hours=1),
            auction_ends_at=ends_at or now + timedelta(days=1),
        )
        db.session.add(vehicle)
        db.session.commit()
        return vehicle

    def valid_auction_form(self, **overrides):
        data = {
            "title": "Ford Mustang",
            "make": "Ford",
            "model": "Mustang",
            "year": "2021",
            "mileage": "12000",
            "mileage_unit": "mi",
            "location": "Dallas, TX",
            "opening_bid": "5000",
            "minimum_increment": "100",
            "currency": "USD",
            "auction_starts_at": (datetime.now(timezone.utc) + timedelta(days=1)).strftime(
                "%Y-%m-%dT%H:%M"
            ),
            "auction_ends_at": (datetime.now(timezone.utc) + timedelta(days=2)).strftime(
                "%Y-%m-%dT%H:%M"
            ),
            "description": "En buenas condiciones.",
        }
        data.update(overrides)
        return data

    def test_public_inventory_only_shows_active_auctions_inside_window(self):
        self.create_vehicle()
        self.create_vehicle(status="borrador", lot_number="LOT-DRAFT", title="Draft listing")
        self.create_vehicle(
            status="programada",
            starts_at=datetime.now(timezone.utc) + timedelta(days=1),
            ends_at=datetime.now(timezone.utc) + timedelta(days=2),
            vin=None,
            lot_number="LOT-SCHEDULED",
            title="Scheduled listing",
        )
        self.create_vehicle(
            status="activa",
            ends_at=datetime.now(timezone.utc) - timedelta(seconds=1),
            vin=None,
            lot_number="LOT-EXPIRED",
            title="Expired listing",
        )

        response = self.client.get("/vehiculos")
        page = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("Honda Civic LX", page)
        self.assertNotIn("Draft listing", page)
        self.assertNotIn("Scheduled listing", page)
        self.assertNotIn("Expired listing", page)

    def test_homepage_includes_reference_sections_and_scheduled_auctions(self):
        active = self.create_vehicle()
        now = datetime.now(timezone.utc)
        scheduled = self.create_vehicle(
            status="programada",
            starts_at=now + timedelta(days=2),
            ends_at=now + timedelta(days=3),
            vin=None,
            lot_number="LOT-SCHEDULED-HOME",
            title="Subasta programada",
        )
        scheduled.image_url = "/static/uploads/vehicles/demo-scheduled.jpg"
        db.session.add(VehicleImage(
            vehicle=scheduled,
            image_url="/static/uploads/vehicles/demo-gallery-2.jpg",
            position=0,
        ))
        db.session.commit()

        page = self.client.get("/").get_data(as_text=True)

        self.assertEqual(self.client.get("/").status_code, 200)
        for text in (
            "Cierran pronto", "Próximas subastas", "Busca por carrocería",
            "Busca por marca", "Busca por tipo de vehículo", "Subastas por ciudad",
            "¿Quieres vender tu vehículo?", scheduled.title, scheduled.image_url, active.title,
        ):
            self.assertIn(text, page)

    def test_inventory_filters_by_make_body_style_type_and_year(self):
        self.create_vehicle()
        ford = self.create_vehicle(
            vin=None,
            lot_number="LOT-FORD",
            title="Ford Explorer",
        )
        ford.make = "Ford"
        ford.model = "Explorer"
        ford.body_style = "SUV"
        ford.vehicle_type = "Camión"
        ford.year = 2022
        db.session.commit()

        make_page = self.client.get("/vehiculos?make=Ford").get_data(as_text=True)
        type_page = self.client.get("/vehiculos?type=Camión").get_data(as_text=True)
        body_page = self.client.get("/vehiculos?body_style=SUV").get_data(as_text=True)
        year_page = self.client.get("/vehiculos?year_from=2021&year_to=2023").get_data(as_text=True)

        self.assertIn("Ford Explorer", make_page)
        self.assertIn("Ford Explorer", type_page)
        self.assertIn("Ford Explorer", body_page)
        self.assertIn("Ford Explorer", year_page)

    def test_search_matches_vin_and_lot_number(self):
        self.create_vehicle(vin="1HGCM82633A004352")
        self.assertIn(
            "Honda Civic LX",
            self.client.get("/vehiculos?q=004352").get_data(as_text=True),
        )
        self.assertIn(
            "Honda Civic LX",
            self.client.get("/vehiculos?q=LOT-1001").get_data(as_text=True),
        )

    def test_advanced_inventory_filters_and_sorting(self):
        vehicle = self.create_vehicle()
        vehicle.primary_damage = "Frontal"
        vehicle.title_status = "Salvamento"
        vehicle.condition_status = "Reparable"
        vehicle.mileage = 42000
        vehicle.year = 2021
        vehicle.current_bid = 2500
        db.session.commit()

        damaged = self.client.get("/vehiculos?damage=Frontal").get_data(as_text=True)
        titled = self.client.get("/vehiculos?title_status=Salvamento").get_data(as_text=True)
        conditioned = self.client.get("/vehiculos?condition=Reparable").get_data(as_text=True)
        mileage = self.client.get("/vehiculos?mileage_from=40000&mileage_to=50000").get_data(as_text=True)
        sorted_page = self.client.get("/vehiculos?sort=bid_asc").get_data(as_text=True)

        self.assertIn("Honda Civic LX", damaged)
        self.assertIn("Honda Civic LX", titled)
        self.assertIn("Honda Civic LX", conditioned)
        self.assertIn("Honda Civic LX", mileage)
        self.assertIn("Honda Civic LX", sorted_page)

    def test_location_filters_and_information_pages(self):
        vehicle = self.create_vehicle()
        vehicle.location = "Miami, FL"
        vehicle.vin = "1HGCM82633A004352"
        vehicle.lot_number = "LOT-MIAMI"
        vehicle.primary_damage = "Frontal"
        db.session.commit()

        location_page = self.client.get("/vehiculos?location=Miami").get_data(as_text=True)
        state_page = self.client.get("/vehiculos?state=FL").get_data(as_text=True)
        detail_page = self.client.get(f"/vehiculos/{vehicle.id}").get_data(as_text=True)

        self.assertIn("Honda Civic LX", location_page)
        self.assertIn("Honda Civic LX", state_page)
        self.assertIn("1HGCM82633A004352", detail_page)
        self.assertIn("LOT-MIAMI", detail_page)
        self.assertIn("Frontal", detail_page)
        self.assertEqual(self.client.get("/informacion/privacidad").status_code, 200)
        self.assertEqual(self.client.get("/informacion/inexistente").status_code, 404)

    def test_homepage_has_dropdown_registration_brand_marks_and_demo_command(self):
        self.create_vehicle()
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("nav-dropdown-toggle", page)
        self.assertIn("Regístrate gratis", page)
        self.assertIn("make-logo", page)
        self.assertIn("Busca por carrocería", page)
        self.assertNotIn("data-language", page)
        self.assertNotIn("Su localización", page)
        self.assertIn("SUV", page)
        self.assertIn("Limusina", page)

        result = self.app.test_cli_runner().invoke(args=["seed-demo"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("vehículos nuevos", result.output)
        self.assertGreaterEqual(Vehicle.query.count(), 19)
        settings = db.session.get(AdminSettings, 1)
        self.assertEqual(settings.phone, "+57 300 000 0000")
        self.assertEqual(settings.contact_email, "ventas@example.com")

    def test_client_can_view_scheduled_but_not_draft_by_direct_id(self):
        now = datetime.now(timezone.utc)
        draft = self.create_vehicle(status="borrador")
        scheduled = self.create_vehicle(
            status="programada",
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=2),
        )
        self.login_as(self.create_user("client@example.com"))
        self.assertEqual(self.client.get(f"/vehiculos/{draft.id}").status_code, 404)
        page = self.client.get(f"/vehiculos/{scheduled.id}")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn('name="amount"', page.get_data(as_text=True))

    def test_admin_can_view_draft_by_direct_id(self):
        draft = self.create_vehicle(status="borrador", vin=None, lot_number=None)
        self.login_as(self.create_user("admin@example.com", role="admin"))
        self.assertEqual(self.client.get(f"/vehiculos/{draft.id}").status_code, 200)

    def test_registration_always_creates_client_even_if_role_is_forged(self):
        response = self.client.post(
            "/registro",
            data={
                "name": "New Member",
                "email": "new@example.com",
                "password": "a-very-long-password",
                "role": "admin",
                "is_admin": "true",
            },
        )

        user = User.query.filter_by(email="new@example.com").one()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(user.role, "client")
        self.assertFalse(user.is_admin)

    def test_client_cannot_create_auction_through_legacy_route_or_admin_route(self):
        self.login_as(self.create_user("client@example.com"))
        self.assertEqual(
            self.client.post("/vender/vehiculos/nuevo", data=self.valid_auction_form()).status_code,
            403,
        )
        self.assertEqual(self.client.get("/admin/subastas/nueva").status_code, 403)

    def test_admin_can_create_auction_as_draft(self):
        self.login_as(self.create_user("admin@example.com", role="admin"))
        response = self.client.post(
            "/admin/subastas/nueva", data=self.valid_auction_form()
        )

        vehicle = Vehicle.query.filter_by(title="Ford Mustang").one()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(vehicle.status, "borrador")
        self.assertIsNone(vehicle.seller_id)
        self.assertEqual(vehicle.vin, None)

    def test_admin_can_edit_vehicle_and_manage_its_image_url(self):
        vehicle = self.create_vehicle(status="borrador", vin=None, lot_number=None)
        self.login_as(self.create_user("admin@example.com", role="admin"))
        response = self.client.post(
            f"/admin/subastas/{vehicle.id}/editar",
            data=self.valid_auction_form(
                title="Ford Mustang editado", image_url="https://example.com/car.jpg"
            ),
        )
        db.session.refresh(vehicle)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(vehicle.title, "Ford Mustang editado")
        self.assertEqual(vehicle.image_url, "https://example.com/car.jpg")

    def test_admin_schedules_and_activates_only_inside_time_window(self):
        start = datetime.now(timezone.utc) + timedelta(days=1)
        vehicle = self.create_vehicle(
            status="borrador",
            starts_at=start,
            ends_at=start + timedelta(days=1),
            vin=None,
            lot_number=None,
        )
        self.login_as(self.create_user("admin@example.com", role="admin"))

        scheduled = self.client.post(
            f"/admin/subastas/{vehicle.id}/estado", data={"status": "programada"}
        )
        early_activation = self.client.post(
            f"/admin/subastas/{vehicle.id}/estado", data={"status": "activa"}
        )
        self.assertEqual(scheduled.status_code, 302)
        self.assertEqual(vehicle.status, "programada")
        self.assertEqual(early_activation.status_code, 409)

        vehicle.auction_starts_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.session.commit()
        activated = self.client.post(
            f"/admin/subastas/{vehicle.id}/estado", data={"status": "activa"}
        )
        self.assertEqual(activated.status_code, 302)
        self.assertEqual(vehicle.status, "activa")

    def test_auction_cannot_close_before_end_but_admin_can_close_after(self):
        vehicle = self.create_vehicle()
        self.login_as(self.create_user("admin@example.com", role="admin"))
        early = self.client.post(
            f"/admin/subastas/{vehicle.id}/estado", data={"status": "cerrada"}
        )
        self.assertEqual(early.status_code, 409)
        vehicle.auction_ends_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.session.commit()
        closed = self.client.post(
            f"/admin/subastas/{vehicle.id}/estado", data={"status": "cerrada"}
        )
        self.assertEqual(closed.status_code, 302)
        self.assertEqual(vehicle.status, "cerrada")

    def test_client_cannot_transition_auction_and_admin_can_cancel_delete(self):
        vehicle = self.create_vehicle(status="borrador", vin=None, lot_number=None)
        self.login_as(self.create_user("client@example.com"))
        denied = self.client.post(
            f"/admin/subastas/{vehicle.id}/estado", data={"status": "cancelada"}
        )
        self.assertEqual(denied.status_code, 403)

        self.login_as(self.create_user("admin@example.com", role="admin"))
        cancelled = self.client.post(
            f"/admin/subastas/{vehicle.id}/estado", data={"status": "cancelada"}
        )
        deleted = self.client.post(f"/admin/subastas/{vehicle.id}/eliminar")
        self.assertEqual(cancelled.status_code, 302)
        self.assertEqual(deleted.status_code, 302)
        self.assertIsNone(db.session.get(Vehicle, vehicle.id))

    def test_client_cannot_bid_before_start_or_after_end(self):
        future = datetime.now(timezone.utc) + timedelta(days=1)
        not_started = self.create_vehicle(
            status="activa",
            starts_at=future,
            ends_at=future + timedelta(days=1),
        )
        expired = self.create_vehicle(
            status="activa",
            starts_at=datetime.now(timezone.utc) - timedelta(days=2),
            ends_at=datetime.now(timezone.utc) - timedelta(seconds=1),
            vin=None,
            lot_number=None,
        )
        self.login_as(self.create_user("client@example.com"))
        self.assertEqual(
            self.client.post(
                f"/vehiculos/{not_started.id}/ofertas", data={"amount": "3600"}
            ).status_code,
            409,
        )
        self.assertEqual(
            self.client.post(
                f"/vehiculos/{expired.id}/ofertas", data={"amount": "3600"}
            ).status_code,
            409,
        )
        self.assertEqual(Bid.query.count(), 0)

    def test_guest_cannot_post_a_bid(self):
        vehicle = self.create_vehicle()
        response = self.client.post(
            f"/vehiculos/{vehicle.id}/ofertas",
            data={"amount": "3500"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/iniciar-sesion", response.headers["Location"])
        self.assertIn(f"/vehiculos/{vehicle.id}", response.headers["Location"])
        self.assertEqual(Bid.query.count(), 0)

    def test_guest_detail_shows_auth_modal_for_bid_and_purchase(self):
        vehicle = self.create_vehicle()
        vehicle.buy_now_price = Decimal("5000")
        db.session.commit()
        page = self.client.get(f"/vehiculos/{vehicle.id}").get_data(as_text=True)
        self.assertIn("data-auth-modal-open", page)
        self.assertIn("Inicia sesión para ofertar", page)
        self.assertIn("Contactar al administrador para comprar", page)

    def test_client_cannot_bid_below_minimum(self):
        vehicle = self.create_vehicle()
        self.login_as(self.create_user("client@example.com"))
        response = self.client.post(
            f"/vehiculos/{vehicle.id}/ofertas", data={"amount": "3499.99"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(vehicle.current_bid, Decimal("3500"))
        self.assertEqual(Bid.query.count(), 0)

    def test_client_can_bid_at_minimum_but_admin_cannot_bid(self):
        vehicle = self.create_vehicle()
        client_user = self.create_user("client@example.com")
        self.login_as(client_user)
        accepted = self.client.post(
            f"/vehiculos/{vehicle.id}/ofertas", data={"amount": "3575.00"}
        )
        self.assertEqual(accepted.status_code, 302)
        self.assertEqual(vehicle.current_bid, Decimal("3575.00"))

        admin_user = self.create_user("admin@example.com", role="admin")
        self.login_as(admin_user)
        admin_bid = self.client.post(
            f"/vehiculos/{vehicle.id}/ofertas", data={"amount": "3650.00"}
        )
        self.assertEqual(admin_bid.status_code, 403)
        self.assertEqual(
            self.client.post(f"/vehiculos/{vehicle.id}/comprar").status_code, 403
        )
        page = self.client.get(f"/vehiculos/{vehicle.id}").get_data(as_text=True)
        self.assertNotIn('name="amount"', page)
        self.assertEqual(vehicle.current_bid, Decimal("3575.00"))
        self.assertEqual(Bid.query.count(), 1)

    def test_admin_can_change_roles_but_last_admin_cannot_be_demoted(self):
        admin_user = self.create_user("admin@example.com", role="admin")
        client_user = self.create_user("client@example.com")
        self.login_as(admin_user)
        last_admin = self.client.post(
            f"/admin/usuarios/{admin_user.id}/rol", data={"role": "client"}
        )
        self.assertEqual(last_admin.status_code, 409)

        changed = self.client.post(
            f"/admin/usuarios/{client_user.id}/rol", data={"role": "admin"}
        )
        self.assertEqual(changed.status_code, 302)
        self.assertEqual(client_user.role, "admin")
        self.assertTrue(client_user.is_admin)

        allowed = self.client.post(
            f"/admin/usuarios/{admin_user.id}/rol", data={"role": "client"}
        )
        self.assertEqual(allowed.status_code, 302)

    def test_login_redirects_by_database_role_and_rejects_external_next(self):
        self.create_user("client@example.com")
        response = self.client.post(
            "/iniciar-sesion?next=https://example.com",
            data={"email": "client@example.com", "password": "a-long-test-password"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/cuenta")

    def test_login_notifies_configured_contact_email(self):
        db.session.add(AdminSettings(
            id=1,
            display_name="José Subastas",
            contact_email="ventas@example.com",
            smtp_host="smtp.gmail.com",
            smtp_port=587,
            smtp_user="cuenta@gmail.com",
            smtp_password="abcd efgh ijkl mnop",
            smtp_use_tls=True,
        ))
        db.session.commit()
        self.create_user("client@example.com")
        with patch("mail_service.smtplib.SMTP") as smtp:
            response = self.client.post(
                "/iniciar-sesion",
                data={
                    "email": "client@example.com",
                    "password": "a-long-test-password",
                },
            )
        self.assertEqual(response.status_code, 302)
        message = smtp.return_value.send_message.call_args.args[0]
        self.assertEqual(message["To"], "ventas@example.com")
        self.assertIn("client@example.com", message.get_body(("plain",)).get_content())

    def test_create_admin_cli_persists_admin_role(self):
        result = self.app.test_cli_runner().invoke(
            args=["create-admin"],
            input="admin@example.com\nSite Admin\nan-extra-long-admin-password\nan-extra-long-admin-password\n",
        )
        self.assertEqual(result.exit_code, 0, result.output)
        user = User.query.filter_by(email="admin@example.com").one()
        self.assertEqual(user.role, "admin")
        self.assertTrue(user.is_admin)

    def test_calendar_replaces_live_auctions(self):
        now = datetime.now(timezone.utc)
        self.create_vehicle(title="Auto abierto")
        self.create_vehicle(
            status="programada", title="Auto próximo",
            starts_at=now + timedelta(days=1), ends_at=now + timedelta(days=2),
        )
        self.assertIn("/calendario", self.client.get("/subastas-en-vivo").headers["Location"])
        page = self.client.get("/calendario").get_data(as_text=True)
        self.assertIn("Auto abierto", page)
        self.assertIn("Auto próximo", page)
        self.assertNotIn("en vivo", self.client.get("/").get_data(as_text=True).lower())

    def test_auctions_open_and_close_on_schedule(self):
        now = datetime.now(timezone.utc)
        opening = self.create_vehicle(status="programada")
        ended = self.create_vehicle(ends_at=now - timedelta(seconds=1), starts_at=now - timedelta(days=1))
        draft = self.create_vehicle(status="borrador")
        self.client.get("/vehiculos")
        db.session.expire_all()
        self.assertEqual(
            [opening.status, ended.status, draft.status], ["activa", "cerrada", "borrador"]
        )

    def test_first_bid_can_match_opening_price_and_next_needs_increment(self):
        vehicle = self.create_vehicle()
        self.login_as(self.create_user("client@example.com"))
        url = f"/vehiculos/{vehicle.id}/ofertas"
        self.assertEqual(self.client.post(url, data={"amount": "3500"}).status_code, 302)
        self.assertEqual(self.client.post(url, data={"amount": "3574.99"}).status_code, 400)
        self.assertEqual(self.client.post(url, data={"amount": "3575"}).status_code, 302)

    def test_winner_is_visible_to_admin_and_bidders_only(self):
        vehicle = self.create_vehicle()
        winner, loser = self.create_user("winner@example.com"), self.create_user("loser@example.com")
        for user, amount in ((loser, "3500"), (winner, "3600")):
            self.login_as(user)
            self.client.post(f"/vehiculos/{vehicle.id}/ofertas", data={"amount": amount})
        vehicle.auction_ends_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.session.commit()

        self.login_as(winner)
        self.assertIn("Ganaste", self.client.get("/cuenta").get_data(as_text=True))
        detail = self.client.get(f"/vehiculos/{vehicle.id}").get_data(as_text=True)
        self.assertIn("Ganaste esta subasta", detail)
        self.login_as(loser)
        self.assertIn("No ganadora", self.client.get("/cuenta").get_data(as_text=True))
        self.login_as(self.create_user("other@example.com"))
        self.assertEqual(self.client.get(f"/vehiculos/{vehicle.id}").status_code, 404)
        self.login_as(self.create_user("admin@example.com", role="admin"))
        self.assertIn("Ganador: winner", self.client.get("/admin/").get_data(as_text=True))

    def sale_form(self, **overrides):
        return {
            "name": "Ana Ruiz", "email": "ana@example.com", "phone": "300 000 0000",
            "make": "Mazda", "model": "3", "year": "2019", "mileage": "50000",
            "location": "Medellín", "message": "Único dueño.", **overrides,
        }

    def test_sale_request_is_saved_and_reaches_the_admin_panel(self):
        self.assertEqual(self.client.post("/vender", data=self.sale_form()).status_code, 302)
        request = ContactRequest.query.one()
        self.assertEqual((request.kind, request.status, request.year), ("venta", "nueva", 2019))
        self.assertEqual(Vehicle.query.count(), 0)

        self.login_as(self.create_user("admin@example.com", role="admin"))
        self.assertIn("ana@example.com", self.client.get("/admin/").get_data(as_text=True))
        form = self.client.get(f"/admin/subastas/nueva?solicitud={request.id}").get_data(as_text=True)
        self.assertIn('value="2019 Mazda 3"', form)
        self.client.post(f"/admin/solicitudes/{request.id}/estado", data={"status": "contactada"})
        self.assertEqual(request.status, "contactada")

    def test_invalid_sale_request_keeps_the_form(self):
        for bad in ({"email": "x"}, {"year": "1500"}, {"year": "a"}, {"mileage": "-1"}, {"message": " "}):
            response = self.client.post("/vender", data=self.sale_form(**bad))
            self.assertEqual(response.status_code, 400)
            self.assertIn('value="Mazda"', response.get_data(as_text=True))
        self.assertEqual(ContactRequest.query.count(), 0)

    def test_client_cannot_update_contact_requests(self):
        self.client.post("/vender", data=self.sale_form())
        self.login_as(self.create_user("client@example.com"))
        response = self.client.post("/admin/solicitudes/1/estado", data={"status": "cerrada"})
        self.assertEqual(response.status_code, 403)

    def test_vehicle_question_is_saved_even_without_email_settings(self):
        vehicle = self.create_vehicle()
        self.login_as(self.create_user("client@example.com"))
        response = self.client.post(
            f"/vehiculos/{vehicle.id}/contactar", data={"message": "¿Tiene llaves?"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ContactRequest.query.one().vehicle_id, vehicle.id)

    def test_admin_can_edit_vehicle_with_uploaded_photo(self):
        vehicle = self.create_vehicle(status="borrador")
        self.login_as(self.create_user("admin@example.com", role="admin"))
        url = f"/admin/subastas/{vehicle.id}/editar"
        photo = "/static/uploads/vehicles/foto.jpg"
        saved = self.client.post(url, data=self.valid_auction_form(image_url=photo))
        self.assertEqual(saved.status_code, 302)
        self.assertEqual(vehicle.image_url, photo)
        rejected = self.client.post(url, data=self.valid_auction_form(image_url="javascript:alert(1)"))
        self.assertEqual(rejected.status_code, 400)

    def test_featured_filters_keep_only_matching_vehicles(self):
        now = datetime.now(timezone.utc)
        matching = self.create_vehicle(title="Coincide", ends_at=now + timedelta(hours=2))
        matching.fuel_type = "Eléctrico"
        matching.buy_now_price = Decimal("9000")
        matching.year = 1990
        other = self.create_vehicle(title="Descartado", ends_at=now + timedelta(days=5))
        other.created_at = now - timedelta(days=30)
        db.session.commit()
        for query in ("new_arrivals=1", "closing_today=1", "buy_now=1", "classic=1", "fuel=Eléctrico"):
            page = self.client.get(f"/vehiculos?{query}").get_data(as_text=True)
            self.assertIn("<h3>Coincide", page, query)
            self.assertNotIn("<h3>Descartado", page, query)

    def test_sorting_keeps_active_filters(self):
        self.create_vehicle()
        page = self.client.get("/vehiculos?make=Honda&buy_now=1").get_data(as_text=True)
        form = page.split('class="finder-sort"')[1].split("</form>")[0]
        self.assertIn('name="make" value="Honda"', form)
        self.assertIn('name="buy_now" value="1"', form)

    def test_purchase_request_goes_to_admin_without_closing_the_auction(self):
        vehicle = self.create_vehicle()
        url = f"/vehiculos/{vehicle.id}/comprar"
        self.assertIn("/iniciar-sesion", self.client.post(url).headers["Location"])
        self.login_as(self.create_user("client@example.com"))
        self.assertEqual(self.client.post(url).status_code, 409)
        vehicle.buy_now_price = Decimal("8000")
        db.session.commit()
        self.assertEqual(self.client.post(url).status_code, 302)
        self.client.post(url)
        request = ContactRequest.query.one()
        self.assertEqual((request.kind, request.vehicle_id), ("compra", vehicle.id))
        self.assertEqual(vehicle.status, "activa")

        self.client.post(f"/vehiculos/{vehicle.id}/ofertas", data={"amount": "8000"})
        self.assertEqual(self.client.post(url).status_code, 409)

    def test_buy_now_price_must_exceed_opening_bid(self):
        self.login_as(self.create_user("admin@example.com", role="admin"))
        for price in ("5000", "-1", "abc"):
            response = self.client.post(
                "/admin/subastas/nueva", data=self.valid_auction_form(buy_now_price=price)
            )
            self.assertEqual(response.status_code, 400)
        self.client.post("/admin/subastas/nueva", data=self.valid_auction_form(buy_now_price="9000"))
        self.assertEqual(Vehicle.query.one().buy_now_price, Decimal("9000"))

    def test_favorites_are_private_and_can_be_toggled(self):
        vehicle = self.create_vehicle()
        draft = self.create_vehicle(status="borrador")
        url = f"/vehiculos/{vehicle.id}/favorito"
        self.login_as(self.create_user("one@example.com"))
        saved = self.client.post(url, data={"next": "/vehiculos?make=Honda"})
        self.assertEqual(saved.headers["Location"], "/vehiculos?make=Honda")
        self.assertIn(vehicle.title, self.client.get("/cuenta").get_data(as_text=True))
        self.assertEqual(self.client.post(f"/vehiculos/{draft.id}/favorito").status_code, 404)
        self.login_as(self.create_user("two@example.com"))
        self.assertNotIn(vehicle.title, self.client.get("/cuenta").get_data(as_text=True))
        for unsafe in ("//evil.example", "/\\evil.example", "https://evil.example"):
            location = self.client.post(url, data={"next": unsafe}).headers["Location"]
            self.assertEqual(location, f"/vehiculos/{vehicle.id}")
        self.assertEqual(Favorite.query.count(), 2)

    def test_calculator_uses_admin_fees(self):
        page = self.client.get("/calculadora?precio=1000").get_data(as_text=True)
        self.assertIn("Aún no hemos publicado las tarifas", page)
        db.session.add(AdminSettings(
            id=1, display_name="Prueba", fee_percent=Decimal("7.5"), fee_fixed=Decimal("50")
        ))
        db.session.commit()
        self.assertIn("$1,125.00", self.client.get("/calculadora?precio=1000").get_data(as_text=True))
        for bad in ("abc", "-5", "NaN"):
            self.assertEqual(self.client.get(f"/calculadora?precio={bad}").status_code, 200)

    def test_site_name_is_configurable(self):
        self.app.config["SITE_NAME"] = "Marca Nueva"
        for path in ("/", "/vehiculos", "/ayuda", "/vender", "/calendario", "/registro"):
            page = self.client.get(path).get_data(as_text=True)
            self.assertIn("Marca Nueva", page)
            self.assertNotIn("better bid", page.lower())

    def test_editing_an_auction_does_not_move_its_dates(self):
        ends_at = datetime(2030, 5, 10, 20, 30, tzinfo=timezone.utc)
        vehicle = self.create_vehicle(status="borrador", ends_at=ends_at)
        self.login_as(self.create_user("admin@example.com", role="admin"))
        url = f"/admin/subastas/{vehicle.id}/editar"
        page = self.client.get(url).get_data(as_text=True)
        self.assertIn('value="2030-05-10T15:30"', page)
        self.client.post(url, data=self.valid_auction_form(auction_ends_at="2030-05-10T15:30"))
        db.session.refresh(vehicle)
        self.assertEqual(vehicle.auction_ends_at.replace(tzinfo=timezone.utc), ends_at)

    def test_upload_rejects_files_that_are_not_images(self):
        self.login_as(self.create_user("admin@example.com", role="admin"))
        data = self.valid_auction_form()
        data["image_file"] = (BytesIO(b"<script>alert(1)</script>"), "foto.png")
        response = self.client.post(
            "/admin/subastas/nueva", data=data, content_type="multipart/form-data"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Vehicle.query.count(), 0)

    def test_admin_can_remove_gallery_photos(self):
        vehicle = self.create_vehicle(status="borrador")
        for position in range(2):
            db.session.add(VehicleImage(
                vehicle=vehicle, position=position,
                image_url=f"/static/uploads/vehicles/{position}.jpg",
            ))
        db.session.commit()
        self.login_as(self.create_user("admin@example.com", role="admin"))
        removed = vehicle.images[0].id
        self.client.post(
            f"/admin/subastas/{vehicle.id}/editar",
            data=self.valid_auction_form(remove_images=str(removed)),
        )
        self.assertEqual([image.position for image in VehicleImage.query.all()], [1])

    def test_seed_updates_demo_lots_without_touching_auctions_with_bids(self):
        run = self.app.test_cli_runner().invoke
        run(args=["seed-demo"])
        vehicle = Vehicle.query.filter_by(lot_number="LOT-FD-002").one()
        db.session.add(Bid(amount=Decimal("9900"), vehicle=vehicle, bidder=self.create_user("a@example.com")))
        vehicle.current_bid = Decimal("9900")
        db.session.commit()
        total = Vehicle.query.count()
        self.assertIn("0 vehículos nuevos", run(args=["seed-demo"]).output)
        db.session.expire_all()
        self.assertEqual(Vehicle.query.count(), total)
        self.assertEqual(vehicle.current_bid, Decimal("9900"))
        static = Path(self.app.static_folder).parent
        for item in Vehicle.query.all():
            for photo in item.photos:
                self.assertTrue((static / photo.lstrip("/")).is_file(), photo)

    def configure_gmail(self, **values):
        db.session.add(AdminSettings(**{
            "id": 1, "display_name": "José Subastas", "contact_email": "ventas@example.com",
            "phone": "300 111 2233", "signature": "Gerente de ventas",
            "smtp_host": "smtp.gmail.com", "smtp_port": 587,
            "smtp_user": "cuenta@gmail.com", "smtp_password": "abcd efgh ijkl mnop",
            "smtp_use_tls": False, **values,
        }))
        db.session.commit()

    def test_question_sends_signed_mail_to_admin_and_client(self):
        self.configure_gmail()
        vehicle = self.create_vehicle()
        self.login_as(self.create_user("client@example.com"))
        with patch("mail_service.smtplib.SMTP") as smtp:
            self.client.post(
                f"/vehiculos/{vehicle.id}/contactar", data={"message": "<b>¿Tiene llaves?</b>"}
            )
        smtp.return_value.starttls.assert_called()
        smtp.return_value.login.assert_called_with("cuenta@gmail.com", "abcdefghijklmnop")
        to_admin, to_client = [call.args[0] for call in smtp.return_value.send_message.call_args_list]
        self.assertEqual(to_admin["To"], "ventas@example.com")
        self.assertEqual(to_admin["Reply-To"], "client@example.com")
        self.assertEqual(to_client["To"], "client@example.com")
        self.assertEqual(to_client["Reply-To"], "ventas@example.com")
        self.assertIn("cuenta@gmail.com", to_client["From"])
        self.assertIn("José Subastas", to_client["From"])
        for kind in ("plain", "html"):
            body = to_client.get_body((kind,)).get_content()
            self.assertIn("Gerente de ventas", body)
            self.assertIn("300 111 2233", body)
        self.assertNotIn("<b>¿Tiene", to_client.get_body(("html",)).get_content())

    def test_login_failures_explain_their_cause(self):
        self.configure_gmail(smtp_user="\u202acuenta@gmail.com\u200b", smtp_password="abcd\u00a0efgh ijkl\u200bmnop")
        self.login_as(self.create_user("admin@example.com", role="admin"))
        cases = (
            (SMTPServerDisconnected("closed"), "puerto 465"),
            (SMTPNotSupportedError("no auth"), "puerto 587"),
            (UnicodeEncodeError("ascii", "ñ", 0, 1, "x"), "carácter no permitido"),
            (SMTPAuthenticationError(535, b"no"), "contraseña de aplicación de 16 letras"),
        )
        for error, text in cases:
            with patch("mail_service.smtplib.SMTP") as smtp:
                smtp.return_value.login.side_effect = error
                page = self.client.post("/admin/configuracion/probar", follow_redirects=True)
            self.assertIn(text, page.get_data(as_text=True))
            smtp.return_value.login.assert_called_with("cuenta@gmail.com", "abcdefghijklmnop")

    def test_saving_a_regular_gmail_password_shows_a_warning(self):
        self.login_as(self.create_user("admin@example.com", role="admin"))
        form = {
            "display_name": "Equipo", "smtp_host": "smtp.gmail.com", "smtp_port": "587",
            "smtp_user": "cuenta@gmail.com", "smtp_password": "MiClave123*",
        }
        url = "/admin/configuracion"
        page = self.client.post(url, data=form, follow_redirects=True).get_data(as_text=True)
        self.assertIn("tiene 11 caracteres", page)
        form["smtp_password"] = "abcd efgh ijkl mnop"
        page = self.client.post(url, data=form, follow_redirects=True).get_data(as_text=True)
        self.assertNotIn("caracteres y las de aplicación", page)

    def test_admin_answers_a_request_by_mail(self):
        self.configure_gmail()
        self.client.post("/vender", data=self.sale_form())
        request = ContactRequest.query.one()
        url = f"/admin/solicitudes/{request.id}/responder"
        self.login_as(self.create_user("client@example.com"))
        self.assertEqual(self.client.post(url, data={"answer": "Hola"}).status_code, 403)
        self.login_as(self.create_user("admin@example.com", role="admin"))
        with patch("mail_service.smtplib.SMTP") as smtp:
            smtp.return_value.login.side_effect = SMTPAuthenticationError(535, b"no")
            page = self.client.post(url, data={"answer": "Hola"}, follow_redirects=True)
            self.assertIn("contraseña de aplicación de 16 letras", page.get_data(as_text=True))
            self.assertEqual(request.status, "nueva")
            smtp.return_value.login.side_effect = None
            self.client.post(url, data={"answer": "Podemos verlo el lunes."})
        message = smtp.return_value.send_message.call_args.args[0]
        self.assertEqual(message["To"], "ana@example.com")
        self.assertIn("Podemos verlo el lunes.", message.get_body(("plain",)).get_content())
        self.assertEqual(request.status, "contactada")

    def test_public_sale_form_confirmation_is_limited_and_does_not_echo_text(self):
        self.configure_gmail()
        with patch("mail_service.smtplib.SMTP") as smtp:
            for _ in range(5):
                self.client.post("/vender", data=self.sale_form(name="Visita spam.example"))
        messages = [call.args[0] for call in smtp.return_value.send_message.call_args_list]
        confirmations = [item for item in messages if item["To"] == "ana@example.com"]
        self.assertEqual(len(confirmations), 3)
        self.assertNotIn("spam.example", confirmations[0].as_string())
        self.assertEqual(ContactRequest.query.count(), 5)

    def test_sale_form_attaches_vehicle_images_to_admin_mail(self):
        self.configure_gmail()
        data = self.sale_form()
        data["image_files"] = [
            (BytesIO(b"\xff\xd8\xfffront-image"), "front.jpg"),
            (BytesIO(b"\x89PNG\r\n\x1a\nside-image"), "side.png"),
        ]
        with patch("mail_service.smtplib.SMTP") as smtp:
            response = self.client.post(
                "/vender",
                data=data,
                content_type="multipart/form-data",
            )
        self.assertEqual(response.status_code, 302)
        messages = [call.args[0] for call in smtp.return_value.send_message.call_args_list]
        admin_message = next(item for item in messages if item["To"] == "ventas@example.com")
        attachments = list(admin_message.iter_attachments())
        self.assertEqual(
            {item.get_filename() for item in attachments},
            {"front.jpg", "side.png"},
        )

    def test_mail_preview_and_test_button_are_admin_only(self):
        self.login_as(self.create_user("client@example.com"))
        self.assertEqual(self.client.get("/admin/configuracion/vista-previa").status_code, 403)
        self.assertEqual(self.client.post("/admin/configuracion/probar").status_code, 403)
        self.login_as(self.create_user("admin@example.com", role="admin"))
        self.assertEqual(self.client.get("/admin/configuracion/vista-previa").status_code, 200)

    def test_state_menu_matches_state_codes(self):
        self.create_vehicle(title="Auto en Miami")
        self.assertIn("Auto en Miami", self.client.get("/vehiculos?state=Florida").get_data(as_text=True))
        self.assertNotIn("Auto en Miami", self.client.get("/vehiculos?state=Texas").get_data(as_text=True))

    def test_contact_route_requires_login(self):
        vehicle = self.create_vehicle()
        response = self.client.post(
            f"/vehiculos/{vehicle.id}/contactar",
            data={"message": "Quiero más información."},
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/iniciar-sesion", response.headers["Location"])

    def test_admin_can_save_professional_contact_settings(self):
        self.login_as(self.create_user("admin@example.com", role="admin"))
        response = self.client.post(
            "/admin/configuracion",
            data={
                "display_name": "Subastas del Norte",
                "contact_email": "ventas@example.com",
                "phone": "+1 555 1234",
                "whatsapp": "+1 555 1234",
                "address": "Miami, FL",
                "signature": "Atentamente,\nEquipo de Subastas",
                "smtp_host": "smtp.example.com",
                "smtp_port": "587",
                "smtp_user": "ventas@example.com",
                "smtp_password": "smtp-secret",
                "smtp_use_tls": "1",
            },
        )
        settings = db.session.get(AdminSettings, 1)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(settings.display_name, "Subastas del Norte")
        self.assertEqual(settings.contact_email, "ventas@example.com")
        self.assertTrue(settings.smtp_use_tls)

    def test_admin_can_upload_multiple_vehicle_images(self):
        self.login_as(self.create_user("admin@example.com", role="admin"))
        data = self.valid_auction_form()
        data["image_files"] = [
            (BytesIO(b"\xff\xd8\xfffirst-image"), "first.jpg"),
            (BytesIO(b"\x89PNG\r\n\x1a\nsecond-image"), "second.png"),
        ]
        response = self.client.post(
            "/admin/subastas/nueva",
            data=data,
            content_type="multipart/form-data",
        )
        vehicle = Vehicle.query.filter_by(title="Ford Mustang").one()
        images = VehicleImage.query.filter_by(vehicle_id=vehicle.id).all()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(images), 2)
        self.assertTrue(vehicle.image_url)


if __name__ == "__main__":
    unittest.main()
