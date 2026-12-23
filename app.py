import os
import secrets
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from flask import Flask, g, render_template, session
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import HTTPException

from admin import admin, create_admin_command
from auth import auth
from auctions import auctions
from extensions import csrf, db, migrate
from models import AdminSettings, User, Vehicle
from mail_service import get_admin_settings

import click


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=os.environ.get(
            "DATABASE_URL",
            "postgresql+psycopg://postgres:postgres@localhost:5432/a_better_bid",
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=40 * 1024 * 1024,
        MAX_IMAGE_BYTES=5 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAIL_HOST=os.environ.get("MAIL_HOST"),
        MAIL_PORT=int(os.environ.get("MAIL_PORT", "587")),
        MAIL_USERNAME=os.environ.get("MAIL_USERNAME"),
        MAIL_PASSWORD=os.environ.get("MAIL_PASSWORD"),
        MAIL_FROM=os.environ.get("MAIL_FROM"),
        MAIL_USE_TLS=os.environ.get("MAIL_USE_TLS", "1") == "1",
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)
    app.register_blueprint(auth)
    app.register_blueprint(auctions)
    app.register_blueprint(admin)
    app.cli.add_command(create_admin_command)

    @app.cli.command("seed-demo")
    def seed_demo_command():
        """Crea inventario y datos de contacto de demostración sin duplicar registros."""
        settings = db.session.get(AdminSettings, 1)
        if settings is None:
            settings = AdminSettings(
                id=1,
                display_name="A Better Bid",
                contact_email="ventas@abetterdemo.test",
                phone="+57 300 123 4567",
                whatsapp="+57 300 123 4567",
                address="Medellín, Colombia",
                signature="Equipo de Subastas",
            )
            db.session.add(settings)

        now = datetime.now(timezone.utc)
        demos = [
            ("2025 Toyota Corolla XLE", "Toyota", "Corolla", "5YFBURHE0SP100001", "LOT-TY-001", "Sedán", "Automóvil", "Miami, FL", "001", "2500"),
            ("2024 Ford Mustang GT", "Ford", "Mustang", "1FA6P8CF0R5100002", "LOT-FD-002", "Coupé", "Automóvil", "Dallas, TX", "002", "9800"),
            ("2023 Honda Civic Sport", "Honda", "Civic", "2HGFE2F53PH100003", "LOT-HN-003", "Sedán", "Automóvil", "Houston, TX", "003", "4200"),
            ("2022 Chevrolet Tahoe LT", "Chevrolet", "Tahoe", "1GNSKHKD0NR100004", "LOT-CV-004", "SUV", "Camioneta", "Phoenix, AZ", "004", "7600"),
            ("2021 BMW 330i", "BMW", "330i", "WBA5R1C07MW100005", "LOT-BM-005", "Sedán", "Automóvil", "Orlando, FL", "005", "6900"),
            ("2024 Jeep Wrangler Sahara", "Jeep", "Wrangler", "1C4HJXDN0RW100006", "LOT-JP-006", "SUV", "Camioneta", "Denver, CO", "006", "10500"),
            ("2022 Nissan Frontier SV", "Nissan", "Frontier", "1N6ED1EK0NN100007", "LOT-NS-007", "Pickup", "Camioneta", "Atlanta, GA", "007", "5500"),
            ("2023 Tesla Model 3", "Tesla", "Model 3", "5YJ3E1EA0PF100008", "LOT-TS-008", "Sedán", "Automóvil", "San Diego, CA", "008", "12500"),
            ("2020 Mercedes-Benz C300", "Mercedes-Benz", "C300", "WDDWF8DB0LR100009", "LOT-MB-009", "Sedán", "Automóvil", "Miami, FL", "009", "7200"),
            ("2019 Ram 1500 Big Horn", "Ram", "1500", "1C6RR7GT0KS100010", "LOT-RM-010", "Pickup", "Camioneta", "Houston, TX", "010", "4800"),
            ("2024 Honda CBR 500R", "Honda", "CBR 500R", "MLHPC46E0R5100011", "LOT-MT-011", "Sport", "Motocicleta", "Los Ángeles, CA", "011", "3900"),
            ("2021 Yamaha VX Cruiser", "Yamaha", "VX Cruiser", "YAMAHA00000010012", "LOT-BT-012", "Embarcación", "Moto acuática", "Orlando, FL", "012", "3200"),
            ("2018 Porsche 911 Cabrio", "Porsche", "911 Cabrio", "WP0CA2A98JS100013", "LOT-CB-013", "Cabrio", "Automóvil", "Miami, FL", "013", "8300"),
            ("2017 Mazda MX-5 Roadster", "Mazda", "MX-5", "JM1NDAC75H0100014", "LOT-RD-014", "Roadster", "Automóvil", "Los Ángeles, CA", "014", "3600"),
            ("2021 Honda Fit Hatchback", "Honda", "Fit", "3HGGK5H82MM100015", "LOT-HB-015", "Hatchback", "Automóvil", "Houston, TX", "015", "2800"),
            ("2022 Kia Carnival Miniván", "Kia", "Carnival", "KNDNC5H35N6100016", "LOT-MV-016", "Miniván", "Camioneta", "Dallas, TX", "016", "6100"),
            ("2019 Volvo V60 Vagón", "Volvo", "V60", "YV1FW90H6K1100017", "LOT-WG-017", "Vagón", "Automóvil", "Seattle, WA", "017", "5200"),
            ("2018 Ford Transit Cargo Van", "Ford", "Transit", "1FTBW2CM0JKA10018", "LOT-CV-018", "Cargo Van", "Camioneta", "Chicago, IL", "018", "4500"),
            ("2020 Lincoln Town Car Limusina", "Lincoln", "Town Car", "1LNBM81W0LY100019", "LOT-LM-019", "Limusina", "Automóvil", "Atlanta, GA", "019", "9200"),
        ]
        image_names = [
            "02a21c7dd08b1b0883adb816ca60862977b3cd5c349b2e9ec4aefa2f32c62fc7.jpg",
            "1488919795eeacb0e04a7af651cc68d3a50f2edd5cb3ca06a67f12f363ae2b02.png",
            "42fd512e003df49f2d935cef7aae18ceaa38c3019944015505dd9e4f1c17c648.png",
            "5e3540fe2c56e616c765bd153f6684b2a36cc4408d9830b9ae03a0aedabe8a2c.png",
            "72b2eb8a23dbb5032fb08211ab9655c8c7e24062de4416ce6abae975e479a86e.gif",
            "74c29e2d31efac1a9aa10e38a0a36de40bcea4480c7e8de75a46d707278f4aad.png",
            "7b17777841e43feb3dccaff239d7191e960eedfe165f782cf7938ee6b85d1dbc.png",
            "8e1f9d0e7b30f4f85a80a8d27e9ad33c9a4e382d3d17e4fb27e906d0d9b7bfe6.jpg",
            "9a5e1d0985241e554228aca082f8f33521f4f2040dde242118119e1a7368bd11.png",
            "a2f8f165cdbbc67f18b38400e0e9d151ded26c29ed6ef9ddd4e72a79797375d0.png",
            "bfeb63ffb4c9ac31ac4275adf1007756da4feef31211288a5c4e7c94afdc739d.png",
        ]
        created = 0
        for index, item in enumerate(demos):
            title, make, model, vin, lot_number, body_style, vehicle_type, location, suffix, bid = item
            if Vehicle.query.filter_by(lot_number=lot_number).first():
                continue
            year = int(title[:4])
            vehicle = Vehicle(
                title=title,
                description="Vehículo de demostración para probar el catálogo, la galería, las ofertas y los filtros.",
                make=make,
                model=model,
                vin=vin,
                lot_number=lot_number,
                vehicle_type=vehicle_type,
                body_style=body_style,
                primary_damage="Sin confirmar",
                damage_notes="Información de prueba. Verifica el vehículo antes de participar.",
                condition_status="Reparable",
                title_status="Salvamento",
                year=year,
                mileage=25000 + index * 3500,
                mileage_unit="mi",
                current_bid=Decimal(bid),
                minimum_increment=Decimal("100"),
                currency="USD",
                location=location,
                image_url=f"/static/uploads/vehicles/{image_names[index % len(image_names)]}",
                status="activa",
                review_status="approved",
                auction_starts_at=now - timedelta(hours=1),
                auction_ends_at=now + timedelta(days=2 + index),
            )
            db.session.add(vehicle)
            created += 1
        db.session.commit()
        click.echo(f"Datos de demostración preparados: {created} vehículos nuevos.")

    @app.before_request
    def load_logged_in_user():
        user_id = session.get("user_id")
        g.user = db.session.get(User, user_id) if user_id is not None else None

    @app.errorhandler(HTTPException)
    def show_error(error):
        messages = {
            401: "Inicia sesión para continuar.",
            403: "No tienes permiso para realizar esta acción.",
            404: "No encontramos esta página o la subasta ya no está disponible.",
            413: "Los archivos superan el límite total de 40 MB.",
        }
        message = messages.get(error.code, "No pudimos completar la solicitud.")
        if isinstance(error, CSRFError):
            message = "El formulario venció. Vuelve a la página anterior, recárgala e inténtalo de nuevo."
        elif error.description and error.description != type(error).description:
            message = error.description
        return render_template("error.html", message=message), error.code

    @app.context_processor
    def inject_template_values():
        return {
            "current_year": date.today().year,
            "current_user": g.get("user"),
            "professional_settings": get_admin_settings(),
        }

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
