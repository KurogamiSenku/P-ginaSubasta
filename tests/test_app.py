import unittest
from io import BytesIO
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app import create_app
from extensions import db
from models import AdminSettings, Bid, ContactRequest, User, Vehicle, VehicleImage


class MarketplaceRoleTests(unittest.TestCase):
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
        self.assertIn("Próximas Subastas de Autos Cerca de Ti", page)
        self.assertIn("Oferta en Autos por Estilo de Carrocería", page)
        self.assertIn("Oferta en Autos por Marca", page)
        self.assertIn("Oferta por Tipo de Vehículo", page)
        self.assertIn("Preguntas Frecuentes sobre la Compra de Autos de Subasta", page)
        self.assertIn("Subastas de Autos de Salvamento", page)
        self.assertIn("Subastas de Autos por Estado", page)
        self.assertIn("Subastas de Vehículos por Ciudad", page)
        self.assertIn("Modelos populares", page)
        self.assertIn("Centro de Soporte", page)
        self.assertIn(scheduled.location, page)
        self.assertIn("auction-card-image", page)
        self.assertIn(scheduled.image_url, page)
        self.assertIn("auction-image-badge", page)
        self.assertIn("auction-card-gallery", page)
        self.assertIn("demo-gallery-2.jpg", page)
        self.assertNotIn("No hay subastas programadas", page)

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
        self.assertIn("body-style-icon", page)
        self.assertIn("SUV", page)
        self.assertIn("Limusina", page)

        result = self.app.test_cli_runner().invoke(args=["seed-demo"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("vehículos nuevos", result.output)
        self.assertGreaterEqual(Vehicle.query.count(), 19)
        settings = db.session.get(AdminSettings, 1)
        self.assertEqual(settings.phone, "+57 300 123 4567")
        self.assertEqual(settings.contact_email, "ventas@abetterdemo.test")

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

    def test_client_cannot_bid_below_minimum(self):
        vehicle = self.create_vehicle()
        self.login_as(self.create_user("client@example.com"))
        response = self.client.post(
            f"/vehiculos/{vehicle.id}/ofertas", data={"amount": "3499.99"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(vehicle.current_bid, Decimal("3500"))
        self.assertEqual(Bid.query.count(), 0)

    def test_client_can_bid_at_minimum_and_admin_can_bid(self):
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
        self.assertEqual(admin_bid.status_code, 302)
        self.assertEqual(vehicle.current_bid, Decimal("3650.00"))
        self.assertEqual(Bid.query.count(), 2)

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
            (BytesIO(b"first-image"), "first.jpg"),
            (BytesIO(b"second-image"), "second.png"),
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
