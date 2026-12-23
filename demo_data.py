"""Inventario de demostración. Los créditos de las fotos están en static/images/demo/CREDITOS.md."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import click
from flask.cli import with_appcontext

from extensions import db
from models import AdminSettings, Vehicle, VehicleImage

# título, marca, modelo, año, VIN, lote, carrocería, tipo, ubicación, combustible,
# título legal, daño, millas, precio inicial, precio fijo, fotos
DEMOS = [
    ("2020 Toyota Corolla XSE", "Toyota", "Corolla", 2020, "5YFBURHE0SP100001", "LOT-TY-001", "Sedán", "Automóvil", "Miami, FL", "Gasolina", "Limpio", "Granizo", 31200, 2500, 9900, ["corolla"]),
    ("2016 Ford Mustang GT", "Ford", "Mustang", 2016, "1FA6P8CF0R5100002", "LOT-FD-002", "Coupé", "Automóvil", "Dallas, TX", "Gasolina", "Salvamento", "Frontal", 48700, 9800, None, ["mustang"]),
    ("2020 Honda Civic Sport", "Honda", "Civic", 2020, "2HGFE2F53PH100003", "LOT-HN-003", "Sedán", "Automóvil", "Houston, TX", "Gasolina", "Salvamento", "Trasero", 39400, 4200, None, ["civic"]),
    ("2023 Chevrolet Tahoe RST", "Chevrolet", "Tahoe", 2023, "1GNSKHKD0NR100004", "LOT-CV-004", "SUV", "Camioneta", "Phoenix, AZ", "Gasolina", "Limpio", "Sin daños", 18900, 17600, 41000, ["tahoe"]),
    ("2020 BMW 330e", "BMW", "330e", 2020, "WBA5R1C07MW100005", "LOT-BM-005", "Sedán", "Automóvil", "Orlando, FL", "Híbrido", "Reconstruido", "Lateral", 35800, 6900, None, ["bmw"]),
    ("2023 Jeep Wrangler Sport S", "Jeep", "Wrangler", 2023, "1C4HJXDN0RW100006", "LOT-JP-006", "SUV", "Camioneta", "Denver, CO", "Gasolina", "Limpio", "Sin daños", 12300, 10500, 27900, ["jeep"]),
    ("2025 Nissan Frontier Pro", "Nissan", "Frontier", 2025, "1N6ED1EK0NN100007", "LOT-NS-007", "Pickup", "Camioneta", "Atlanta, GA", "Diésel", "Salvamento", "Mecánico", 6400, 8500, None, ["frontier-1", "frontier-2"]),
    ("2024 Tesla Model 3", "Tesla", "Model 3", 2024, "5YJ3E1EA0PF100008", "LOT-TS-008", "Sedán", "Automóvil", "San Diego, CA", "Eléctrico", "Limpio", "Sin daños", 9800, 12500, 28500, ["tesla-1", "tesla-2", "tesla-3"]),
    ("2015 Mercedes-Benz C180", "Mercedes-Benz", "C180", 2015, "WDDWF8DB0LR100009", "LOT-MB-009", "Sedán", "Automóvil", "Miami, FL", "Gasolina", "Reparado", "Inundación", 61500, 7200, None, ["mercedes-1", "mercedes-2", "mercedes-3"]),
    ("2022 Ram 1500 Limited", "Ram", "1500", 2022, "1C6RR7GT0KS100010", "LOT-RM-010", "Pickup", "Camioneta", "Houston, TX", "Gasolina", "Salvamento", "Trasero", 27600, 14800, 33000, ["ram-1", "ram-2"]),
    ("2006 Honda CBR 1000RR", "Honda", "CBR 1000RR", 2006, "MLHPC46E0R5100011", "LOT-MT-011", "Deportiva", "Motocicleta", "Los Ángeles, CA", "Gasolina", "Limpio", "Sin daños", 8200, 3900, None, ["cbr"]),
    ("2010 Yamaha WaveRunner", "Yamaha", "WaveRunner", 2010, "YAMAHA00000010012", "LOT-BT-012", None, "Moto acuática", "Orlando, FL", "Gasolina", "Limpio", "Sin confirmar", 0, 1800, None, ["yamaha"]),
    ("2020 Porsche 911 Carrera 4S Cabriolet", "Porsche", "911", 2020, "WP0CA2A98JS100013", "LOT-CB-013", "Cabrio", "Automóvil", "Miami, FL", "Gasolina", "Salvamento", "Lateral", 14100, 38300, None, ["porsche"]),
    ("2018 Mazda MX-5 RF", "Mazda", "MX-5", 2018, "JM1NDAC75H0100014", "LOT-RD-014", "Roadster", "Automóvil", "Los Ángeles, CA", "Gasolina", "Limpio", "Vandalismo", 29900, 5600, 15500, ["mx5-1", "mx5-2"]),
    ("2016 Honda Fit Hybrid", "Honda", "Fit", 2016, "3HGGK5H82MM100015", "LOT-HB-015", "Hatchback", "Automóvil", "Houston, TX", "Híbrido", "Reconstruido", "Frontal", 72300, 2800, None, ["fit-1", "fit-2"]),
    ("2022 Kia Carnival SX", "Kia", "Carnival", 2022, "KNDNC5H35N6100016", "LOT-MV-016", "Miniván", "Camioneta", "Dallas, TX", "Gasolina", "Limpio", "Granizo", 33700, 9100, None, ["carnival"]),
    ("2019 Volvo V60 D4", "Volvo", "V60", 2019, "YV1FW90H6K1100017", "LOT-WG-017", "Vagón", "Automóvil", "Seattle, WA", "Diésel", "Limpio", "Sin daños", 54200, 6200, 16900, ["volvo-1", "volvo-2"]),
    ("2024 Ford Transit Camper", "Ford", "Transit", 2024, "1FTBW2CM0JKA10018", "LOT-CV-018", "Cargo Van", "Casa rodante", "Chicago, IL", "Diésel", "Limpio", "Sin daños", 7600, 21500, None, ["transit"]),
    ("1988 Lincoln Town Car Limusina", "Lincoln", "Town Car", 1988, "1LNBM81W0LY100019", "LOT-LM-019", "Limusina", "Automóvil", "Atlanta, GA", "Gasolina", "Limpio", "Sin confirmar", 98400, 9200, None, ["lincoln-1", "lincoln-2"]),
]
FIELDS = (
    "title", "make", "model", "year", "vin", "lot_number", "body_style", "vehicle_type",
    "location", "fuel_type", "title_status", "primary_damage", "mileage",
)


@click.command("seed-demo")
@with_appcontext
def seed_demo_command():
    """Crea o actualiza el inventario de demostración (lotes LOT-XX-001 a 019)."""
    if db.session.get(AdminSettings, 1) is None:
        db.session.add(
            AdminSettings(
                id=1,
                display_name="Equipo de subastas",
                contact_email="ventas@example.com",
                phone="+57 300 000 0000",
                whatsapp="+57 300 000 0000",
                address="Medellín, Colombia",
                signature="Equipo de Subastas",
            )
        )

    now = datetime.now(timezone.utc)
    created = updated = 0
    for index, item in enumerate(DEMOS):
        values = dict(zip(FIELDS, item[:13]))
        opening_bid, buy_now_price, photos = item[13:]
        vehicle = Vehicle.query.filter_by(lot_number=values["lot_number"]).first()
        if vehicle is None:
            vehicle = Vehicle(**values, minimum_increment=Decimal("100"), review_status="approved")
            db.session.add(vehicle)
            created += 1
        else:
            for field, value in values.items():
                setattr(vehicle, field, value)
            updated += 1

        vehicle.description = "Vehículo de demostración. La foto es ilustrativa y los datos son ficticios."
        vehicle.damage_notes = None
        vehicle.condition_status = (
            "Operativo" if values["primary_damage"] == "Sin daños" else "Reparable"
        )
        vehicle.mileage_unit = "mi"
        vehicle.currency = "USD"
        vehicle.buy_now_price = Decimal(buy_now_price) if buy_now_price else None
        urls = [f"/static/images/demo/{name}.jpg" for name in photos]
        vehicle.image_url = urls[0]
        vehicle.images = [
            VehicleImage(image_url=url, position=position)
            for position, url in enumerate(urls[1:])
        ]
        # Las subastas con ofertas conservan su precio, su estado y sus fechas.
        if not vehicle.bids:
            upcoming = index in (9, 12, 16)
            vehicle.current_bid = Decimal(opening_bid)
            vehicle.status = "programada" if upcoming else "activa"
            vehicle.auction_starts_at = now + timedelta(days=2) if upcoming else now - timedelta(hours=1)
            vehicle.auction_ends_at = now + timedelta(days=4 if upcoming else 0, hours=7 + index * 13)
    db.session.commit()
    click.echo(
        f"Datos de demostración preparados: {created} vehículos nuevos y {updated} actualizados."
    )
