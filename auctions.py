import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import selectinload

from auth_utils import login_required, role_required
from extensions import db
from models import Bid, ContactRequest, User, Vehicle
from mail_service import get_admin_settings, send_mail

auctions = Blueprint("auctions", __name__)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Los vehículos guardan "Ciudad, CÓDIGO"; el menú muestra el nombre del estado.
STATE_CODES = {
    "california": "CA", "florida": "FL", "texas": "TX", "nueva york": "NY",
    "colorado": "CO", "míchigan": "MI", "washington": "WA", "luisiana": "LA",
    "minnesota": "MN", "carolina del norte": "NC", "ohio": "OH", "oregón": "OR",
    "carolina del sur": "SC", "tennessee": "TN",
}

VEHICLE_TYPE_CATEGORIES = [
    {"name": "Carros", "icon": "car-side.svg", "aliases": ("Automóvil", "Automovil", "Carro", "Carros", "Camioneta", "Camionetas")},
    {"name": "Tracto Camiones", "icon": "truck.svg", "aliases": ("Tracto camión", "Tracto camion", "Camión", "Camion", "Tracto Camiones")},
    {"name": "Casas rodantes / RV", "icon": "caravan.svg", "aliases": ("Casa rodante", "Casas rodantes / RV", "RV", "Vehículo recreativo", "Vehiculo recreativo")},
    {"name": "Motos", "icon": "motorcycle.svg", "aliases": ("Motocicleta", "Moto", "Motos")},
    {"name": "Autobuses", "icon": "bus-simple.svg", "aliases": ("Autobús", "Autobus", "Bus", "Autobuses")},
    {"name": "Remolques", "icon": "trailer.svg", "aliases": ("Remolque", "Trailer", "Remolques", "Trailers")},
    {"name": "Barcos", "icon": "sailboat.svg", "aliases": ("Barco", "Embarcación", "Embarcacion", "Barcos")},
    {"name": "Motos acuáticas", "icon": "jetski.svg", "aliases": ("Moto acuática", "Moto acuatica", "Jet ski", "Jetski", "Motos acuáticas")},
    {"name": "Motos de nieve", "icon": "snowmobile.svg", "aliases": ("Moto de nieve", "Motonieve", "Snowmobile", "Motos de nieve")},
    {"name": "Maquinaria", "icon": "tractor.svg", "aliases": ("Maquinaria", "Equipo pesado", "Maquinaria pesada")},
]


def utc_now():
    return datetime.now(timezone.utc)


def as_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def sync_auction_states():
    """Abre y cierra las subastas según su horario, sin intervención manual."""
    now = utc_now()
    closed = db.session.execute(
        update(Vehicle)
        .where(
            Vehicle.status.in_(("programada", "activa")),
            Vehicle.auction_ends_at <= now,
        )
        .values(status="cerrada")
        .execution_options(synchronize_session=False)
    )
    opened = db.session.execute(
        update(Vehicle)
        .where(
            Vehicle.status == "programada",
            Vehicle.auction_starts_at <= now,
            Vehicle.auction_ends_at > now,
        )
        .values(status="activa")
        .execution_options(synchronize_session=False)
    )
    if closed.rowcount or opened.rowcount:
        db.session.commit()


@auctions.before_app_request
def refresh_auction_states():
    if request.method == "GET" and request.endpoint not in {None, "static"}:
        sync_auction_states()


def notify_administrator(subject, details, reply_to):
    """Avisa por correo. La solicitud ya está guardada, así que un fallo no la pierde."""
    settings = get_admin_settings()
    sent, error = send_mail(settings.contact_email, subject, details, reply_to=reply_to)
    if not sent:
        current_app.logger.warning("Aviso al administrador sin enviar: %s", error)


def can_view_vehicle(vehicle):
    if g.user is not None and g.user.role == "admin":
        return True
    if vehicle.status == "programada" or is_publicly_available(vehicle):
        return True
    return (
        g.user is not None
        and vehicle.status in {"activa", "cerrada", "cancelada"}
        and any(bid.bidder_id == g.user.id for bid in vehicle.bids)
    )


def is_publicly_available(vehicle, now=None):
    now = now or utc_now()
    return (
        vehicle.status == "activa"
        and vehicle.auction_starts_at is not None
        and vehicle.auction_ends_at is not None
        and as_utc(vehicle.auction_starts_at) <= now
        and as_utc(vehicle.auction_ends_at) > now
    )


def find_vehicles(
    search,
    limit=None,
    make=None,
    model=None,
    body_style=None,
    vehicle_type=None,
    year_from=None,
    year_to=None,
    location=None,
    state=None,
    primary_damage=None,
    title_status=None,
    condition_status=None,
    mileage_from=None,
    mileage_to=None,
    sort=None,
):
    now = utc_now()
    query = Vehicle.query.filter(
        Vehicle.status == "activa",
        Vehicle.auction_starts_at <= now,
        Vehicle.auction_ends_at > now,
    )
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Vehicle.make.ilike(pattern),
                Vehicle.model.ilike(pattern),
                Vehicle.title.ilike(pattern),
                Vehicle.location.ilike(pattern),
                Vehicle.vin.ilike(pattern),
                Vehicle.lot_number.ilike(pattern),
            )
        )
    if make:
        query = query.filter(Vehicle.make.ilike(make))
    if model:
        query = query.filter(Vehicle.model.ilike(model))
    if body_style:
        body_style_aliases = {
            "suv": ["SUV", "Utilitario deportivo"],
            "sedan": ["Sedán", "Sedan"],
            "sedán": ["Sedán", "Sedan"],
            "pickup": ["Pickup", "Camioneta pickup", "Pick-up"],
            "coupe": ["Coupé", "Coupe"],
            "coupé": ["Coupé", "Coupe"],
            "cabrio": ["Cabrio", "Convertible", "Descapotable"],
            "roadster": ["Roadster"],
            "hatchback": ["Hatchback", "Compacto"],
            "minivan": ["Miniván", "Minivan", "Monovolumen"],
            "miniván": ["Miniván", "Minivan", "Monovolumen"],
            "vagon": ["Vagón", "Wagon", "Station wagon"],
            "vagón": ["Vagón", "Wagon", "Station wagon"],
            "cargo van": ["Cargo Van", "Panel", "Furgoneta"],
            "limusina": ["Limusina", "Limousine"],
        }
        aliases = body_style_aliases.get(body_style.strip().lower(), [body_style])
        query = query.filter(
            or_(*(Vehicle.body_style.ilike(alias) for alias in aliases))
        )
    if vehicle_type:
        category = next(
            (
                item
                for item in VEHICLE_TYPE_CATEGORIES
                if item["name"].casefold() == vehicle_type.casefold()
                or any(alias.casefold() == vehicle_type.casefold() for alias in item["aliases"])
            ),
            None,
        )
        type_aliases = category["aliases"] if category else (vehicle_type,)
        query = query.filter(
            or_(*(Vehicle.vehicle_type.ilike(alias) for alias in type_aliases))
        )
    if year_from:
        try:
            query = query.filter(Vehicle.year >= int(year_from))
        except (TypeError, ValueError):
            pass
    if year_to:
        try:
            query = query.filter(Vehicle.year <= int(year_to))
        except (TypeError, ValueError):
            pass
    if location:
        query = query.filter(Vehicle.location.ilike(f"%{location}%"))
    if state:
        code = STATE_CODES.get(state.casefold(), state)
        query = query.filter(
            or_(
                Vehicle.location.ilike(f"%, {code}"),
                Vehicle.location.ilike(f"%, {state}"),
            )
        )
    if primary_damage:
        query = query.filter(Vehicle.primary_damage.ilike(primary_damage))
    if title_status:
        query = query.filter(Vehicle.title_status.ilike(title_status))
    if condition_status:
        query = query.filter(Vehicle.condition_status.ilike(condition_status))
    if mileage_from:
        try:
            query = query.filter(Vehicle.mileage >= int(mileage_from))
        except (TypeError, ValueError):
            pass
    if mileage_to:
        try:
            query = query.filter(Vehicle.mileage <= int(mileage_to))
        except (TypeError, ValueError):
            pass

    sort_options = {
        "year_desc": Vehicle.year.desc(),
        "year_asc": Vehicle.year.asc(),
        "mileage_asc": Vehicle.mileage.asc(),
        "mileage_desc": Vehicle.mileage.desc(),
        "bid_asc": Vehicle.current_bid.asc(),
        "bid_desc": Vehicle.current_bid.desc(),
        "ending_soon": Vehicle.auction_ends_at.asc(),
        "newest": Vehicle.created_at.desc(),
    }
    query = query.order_by(sort_options.get(sort, Vehicle.auction_ends_at.asc()))
    if limit is not None:
        query = query.limit(limit)
    return query.all()


@auctions.get("/")
def index():
    search = request.args.get("q", "").strip()
    now = utc_now()
    upcoming_auctions = (
        Vehicle.query.filter(
            Vehicle.status == "programada",
            Vehicle.auction_starts_at > now,
            Vehicle.auction_ends_at > now,
        )
        .options(selectinload(Vehicle.images))
        .order_by(Vehicle.auction_starts_at.asc())
        .limit(4)
        .all()
    )

    def counts_by(column, limit=24):
        rows = (
            db.session.query(column, func.count(Vehicle.id))
            .filter(
                Vehicle.status == "activa",
                Vehicle.auction_starts_at <= now,
                Vehicle.auction_ends_at > now,
                column.isnot(None),
                column != "",
            )
            .group_by(column)
            .order_by(func.count(Vehicle.id).desc(), column.asc())
            .limit(limit)
            .all()
        )
        return [{"name": name, "count": count} for name, count in rows]

    raw_body_styles = counts_by(Vehicle.body_style, 50)
    body_style_aliases = {
        "SUV": {"suv", "utilitario deportivo"},
        "Sedán": {"sedan", "sedán"},
        "Pickup": {"pickup", "camioneta pickup", "pick-up"},
        "Coupé": {"coupe", "coupé"},
        "Cabrio": {"cabrio", "convertible", "descapotable"},
        "Roadster": {"roadster"},
        "Hatchback": {"hatchback", "compacto"},
        "Miniván": {"minivan", "miniván", "monovolumen"},
        "Vagón": {"wagon", "station wagon", "vagón"},
        "Cargo Van": {"cargo van", "panel", "furgoneta"},
        "Limusina": {"limousine", "limusina"},
    }
    body_styles = []
    for label, aliases in body_style_aliases.items():
        count = sum(
            item["count"]
            for item in raw_body_styles
            if item["name"].strip().lower() in aliases
        )
        body_styles.append({"name": label, "count": count})

    location_rows = (
        db.session.query(Vehicle.location, func.count(Vehicle.id))
        .filter(
            Vehicle.status == "activa",
            Vehicle.auction_starts_at <= now,
            Vehicle.auction_ends_at > now,
            Vehicle.location.isnot(None),
            Vehicle.location != "",
        )
        .group_by(Vehicle.location)
        .order_by(func.count(Vehicle.id).desc(), Vehicle.location.asc())
        .limit(24)
        .all()
    )
    location_counts = [
        {"name": location, "count": count} for location, count in location_rows
    ]

    state_counts = []
    for location, count in location_rows:
        if "," not in location:
            continue
        state = location.rsplit(",", 1)[1].strip()
        existing = next(
            (item for item in state_counts if item["name"] == state),
            None,
        )
        if existing:
            existing["count"] += count
        else:
            state_counts.append({"name": state, "count": count})
    state_counts.sort(key=lambda item: (-item["count"], item["name"]))
    make_logo_slugs = {
        "acura": "acura",
        "alfa romeo": "alfaromeo",
        "aston martin": "astonmartin",
        "audi": "audi",
        "bentley": "bentley",
        "bmw": "bmw",
        "cadillac": "cadillac",
        "chevrolet": "chevrolet",
        "dodge": "dodge",
        "ferrari": "ferrari",
        "ford": "ford",
        "genesis": "genesis",
        "gmc": "gmc",
        "honda": "honda",
        "hyundai": "hyundai",
        "infiniti": "infiniti",
        "jeep": "jeep",
        "kia": "kia",
        "lamborghini": "lamborghini",
        "land rover": "landrover",
        "lexus": "lexus",
        "mazda": "mazda",
        "mercedes-benz": "mercedesbenz",
        "mini": "mini",
        "mitsubishi": "mitsubishi",
        "nissan": "nissan",
        "porsche": "porsche",
        "ram": "ram",
        "subaru": "subaru",
        "tesla": "tesla",
        "toyota": "toyota",
        "volkswagen": "volkswagen",
        "isuzu": "isuzu",
        "jaguar": "jaguar",
        "lincoln": "lincoln",
        "mclaren": "mclaren",
        "mclaren automotive": "mclaren",
        "rolls royce": "rollsroyce",
        "rolls-royce": "rollsroyce",
        "alfa romeo": "alfaromeo",
        "aston martin": "astonmartin",
        "maserati": "maserati",
        "peterbilt": "peterbilt",
        "freightliner": "freightliner",
        "harley-davidson": "harleydavidson",
        "ducati": "ducati",
        "ktm": "ktm",
        "rivian": "rivian",
        "lotus": "lotus",
        "smart": "smart",
        "suzuki": "suzuki",
        "genesis": "genesis",
        "fiat": "fiat",
        "pontiac": "pontiac",
        "mercury": "mercury",
        "saturn": "saturn",
        "plymouth": "plymouth",
        "kenworth": "kenworth",
        "airstream": "airstream",
    }
    brand_logo_dir = Path(__file__).resolve().parent / "static" / "images" / "brands"
    make_logo_slugs = {
        make: slug
        for make, slug in make_logo_slugs.items()
        if (brand_logo_dir / f"{slug}.svg").is_file()
    }
    make_counts = {
        item["name"].casefold(): item["count"]
        for item in counts_by(Vehicle.make, 100)
    }
    featured_makes = [
        "Chevrolet", "Ford", "Toyota", "BMW", "Mercedes-Benz", "Audi",
        "Nissan", "Honda", "Dodge", "Porsche", "Jeep", "Cadillac",
        "Tesla", "Acura", "Hyundai", "Volkswagen", "GMC", "Land Rover",
        "Mazda", "Infiniti", "Subaru", "KIA", "Bentley", "RAM",
    ]
    makes = [
        {"name": name, "count": make_counts.get(name.casefold(), 0)}
        for name in featured_makes
        if name.casefold() in make_logo_slugs
    ]
    more_make_names = [
        "Alfa Romeo", "Aston Martin", "Ferrari", "Fiat", "Genesis", "Jaguar",
        "Lamborghini", "Lincoln", "Lotus", "Maserati", "McLaren Automotive",
        "Mercury", "MINI", "Plymouth", "Pontiac", "Rolls Royce", "Saturn",
        "Smart", "Suzuki",
    ]
    additional_makes = [
        {"name": name, "count": make_counts.get(name.casefold(), 0)}
        for name in more_make_names
    ]
    raw_vehicle_types = counts_by(Vehicle.vehicle_type, 100)
    vehicle_types = []
    for category in VEHICLE_TYPE_CATEGORIES:
        aliases = {alias.casefold() for alias in category["aliases"]}
        matching_types = [
            item for item in raw_vehicle_types if item["name"].strip().casefold() in aliases
        ]
        filter_type = matching_types[0]["name"] if matching_types else category["name"]
        vehicle_types.append({
            "name": category["name"],
            "icon": category["icon"],
            "filter_type": filter_type,
            "count": sum(item["count"] for item in matching_types),
        })
    popular_models = counts_by(Vehicle.model, 24)
    active_vehicle_count = Vehicle.query.filter(
        Vehicle.status == "activa",
        Vehicle.auction_starts_at <= now,
        Vehicle.auction_ends_at > now,
    ).count()
    registered_user_count = User.query.count()

    return render_template(
        "index.html",
        vehicles=find_vehicles(search, limit=6),
        search=search,
        upcoming_auctions=upcoming_auctions,
        body_styles=body_styles,
        makes=makes,
        additional_makes=additional_makes,
        vehicle_types=vehicle_types,
        location_counts=location_counts,
        state_counts=state_counts[:24],
        make_logo_slugs=make_logo_slugs,
        popular_models=popular_models,
        active_vehicle_count=active_vehicle_count,
        upcoming_auction_count=len(upcoming_auctions),
        registered_user_count=registered_user_count,
    )


@auctions.get("/vehiculos")
def vehicles():
    search = request.args.get("q", "").strip()
    make = request.args.get("make", "").strip()
    model = request.args.get("model", "").strip()
    body_style = request.args.get("body_style", "").strip()
    vehicle_type = request.args.get("type", "").strip()
    year_from = request.args.get("year_from", "").strip()
    year_to = request.args.get("year_to", "").strip()
    location = request.args.get("location", "").strip()
    state = request.args.get("state", "").strip()
    primary_damage = request.args.get("damage", "").strip()
    title_status = request.args.get("title_status", "").strip()
    condition_status = request.args.get("condition", "").strip()
    mileage_from = request.args.get("mileage_from", "").strip()
    mileage_to = request.args.get("mileage_to", "").strip()
    sort = request.args.get("sort", "").strip()
    vehicles = find_vehicles(
        search,
        make=make or None,
        model=model or None,
        body_style=body_style or None,
        vehicle_type=vehicle_type or None,
        year_from=year_from or None,
        year_to=year_to or None,
        location=location or None,
        state=state or None,
        primary_damage=primary_damage or None,
        title_status=title_status or None,
        condition_status=condition_status or None,
        mileage_from=mileage_from or None,
        mileage_to=mileage_to or None,
        sort=sort or None,
    )
    return render_template(
        "vehicles.html",
        vehicles=vehicles,
        search=search,
        make=make,
        model=model,
        body_style=body_style,
        vehicle_type=vehicle_type,
        year_from=year_from,
        year_to=year_to,
        location=location,
        state=state,
        primary_damage=primary_damage,
        title_status=title_status,
        condition_status=condition_status,
        mileage_from=mileage_from,
        mileage_to=mileage_to,
        sort=sort,
    )


@auctions.get("/calendario")
def calendar():
    now = utc_now()
    vehicles = (
        Vehicle.query.filter(
            or_(
                Vehicle.status == "programada",
                and_(Vehicle.status == "activa", Vehicle.auction_starts_at <= now),
            ),
            Vehicle.auction_ends_at > now,
        )
        .order_by(Vehicle.auction_starts_at.asc(), Vehicle.id.asc())
        .all()
    )
    return render_template(
        "calendar.html",
        open_auctions=sorted(
            (item for item in vehicles if item.status == "activa"),
            key=lambda item: item.auction_ends_at,
        ),
        upcoming_auctions=[item for item in vehicles if item.status == "programada"],
    )


@auctions.get("/subastas-en-vivo")
def live_auctions():
    return redirect(url_for("auctions.calendar"))


@auctions.get("/informacion/<slug>")
def informacion(slug):
    pages = {
        "terminos": (
            "Términos de servicio",
            "El uso de esta plataforma está sujeto a verificar la información de cada subasta, respetar las reglas de oferta y coordinar cualquier operación con el administrador.",
        ),
        "privacidad": (
            "Política de privacidad",
            "La plataforma procesa los datos necesarios para autenticación, ofertas, consultas y administración de subastas. No compartas contraseñas ni datos sensibles innecesarios.",
        ),
        "accesibilidad": (
            "Declaración de accesibilidad",
            "Buscamos ofrecer navegación clara mediante estructura semántica, etiquetas, contrastes legibles y controles adaptables a dispositivos móviles.",
        ),
    }
    page = pages.get(slug)
    if page is None:
        abort(404)
    return render_template(
        "information.html",
        page_title=page[0],
        page_content=page[1],
    )


@auctions.get("/vehiculos/<int:vehicle_id>")
def vehicle_detail(vehicle_id):
    vehicle = db.get_or_404(Vehicle, vehicle_id)
    if not can_view_vehicle(vehicle):
        abort(404)
    auction_open = is_publicly_available(vehicle)
    return render_template(
        "auctions/detail.html",
        vehicle=vehicle,
        next_bid=vehicle.next_bid,
        auction_open=auction_open,
    )


@auctions.post("/vehiculos/<int:vehicle_id>/contactar")
@login_required
def contact_administrator(vehicle_id):
    vehicle = db.get_or_404(Vehicle, vehicle_id)
    if not can_view_vehicle(vehicle):
        abort(404)
    message = request.form.get("message", "").strip()
    if not message or len(message) > 5000:
        abort(400, description="Escribe un mensaje válido de máximo 5000 caracteres.")

    db.session.add(
        ContactRequest(
            kind="consulta",
            name=g.user.name,
            email=g.user.email,
            message=message,
            user_id=g.user.id,
            vehicle_id=vehicle.id,
        )
    )
    db.session.commit()
    notify_administrator(
        f"Consulta sobre {vehicle.title}",
        f"{g.user.name} ({g.user.email}) quiere hablar contigo sobre "
        f"{vehicle.title}, lote {vehicle.lot_number or 'sin número'}.\n\n"
        f"Mensaje:\n{message}",
        g.user.email,
    )
    flash("El administrador recibió tu consulta y te responderá por correo.", "success")
    return redirect(url_for("auctions.vehicle_detail", vehicle_id=vehicle_id))


@auctions.route("/vender", methods=["GET", "POST"])
def sell_vehicle():
    if request.method == "GET":
        return render_template("sell.html", values={})

    values = {key: value.strip() for key, value in request.form.items()}
    error = None
    year = mileage = None
    try:
        year = int(values.get("year", ""))
        mileage = int(values["mileage"]) if values.get("mileage") else None
    except ValueError:
        error = "Revisa el año y el kilometraje."

    limits = {
        "name": ("tu nombre", 120), "make": ("la marca", 80),
        "model": ("el modelo", 100), "location": ("la ubicación", 120),
        "message": ("los detalles del vehículo", 5000),
    }
    for field, (label, maximum) in limits.items():
        if error is None and not 0 < len(values.get(field, "")) <= maximum:
            error = f"Escribe {label} (máximo {maximum} caracteres)."
    if error is None:
        email = values.get("email", "").lower()
        if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
            error = "Escribe un correo electrónico válido."
        elif len(values.get("phone", "")) > 40:
            error = "El teléfono no puede superar 40 caracteres."
        elif not 1886 <= year <= utc_now().year + 1:
            error = "El año del vehículo no es válido."
        elif mileage is not None and not 0 <= mileage <= 10_000_000:
            error = "El kilometraje no es válido."
    if error:
        flash(error, "error")
        return render_template("sell.html", values=values), 400

    db.session.add(
        ContactRequest(
            kind="venta",
            name=values["name"],
            email=email,
            phone=values.get("phone") or None,
            make=values["make"],
            model=values["model"],
            year=year,
            mileage=mileage,
            location=values["location"],
            message=values["message"],
            user_id=g.user.id if g.user else None,
        )
    )
    db.session.commit()
    notify_administrator(
        f"Quieren vender: {year} {values['make']} {values['model']}",
        f"{values['name']} quiere vender un vehículo.\n\n"
        f"Vehículo: {year} {values['make']} {values['model']}\n"
        f"Kilometraje: {mileage if mileage is not None else 'Sin indicar'}\n"
        f"Ubicación: {values['location']}\n"
        f"Correo: {email}\n"
        f"Teléfono: {values.get('phone') or 'Sin indicar'}\n\n"
        f"Detalles:\n{values['message']}",
        email,
    )
    flash("Recibimos tu solicitud. El administrador se comunicará contigo.", "success")
    return redirect(url_for("auctions.sell_vehicle"))


@auctions.route("/vender/vehiculos/nuevo", methods=["GET", "POST"])
@login_required
@role_required("admin")
def create_vehicle_redirect():
    return redirect(url_for("admin.create_auction"))


@auctions.post("/vehiculos/<int:vehicle_id>/ofertas")
@login_required
@role_required("client", "admin")
def place_bid(vehicle_id):
    vehicle = db.session.execute(
        select(Vehicle).where(Vehicle.id == vehicle_id).with_for_update()
    ).scalar_one_or_none()
    if vehicle is None:
        abort(404)
    if not is_publicly_available(vehicle):
        abort(409, description="La subasta no está activa dentro de su horario permitido.")

    try:
        amount = Decimal(request.form.get("amount", ""))
    except (InvalidOperation, ValueError):
        abort(400, description="Ingresa un monto de oferta válido.")

    minimum_bid = vehicle.next_bid
    if (
        not amount.is_finite()
        or amount < minimum_bid
        or amount.as_tuple().exponent < -2
        or amount >= Decimal("10000000000")
    ):
        abort(400, description=f"La oferta debe ser de al menos ${minimum_bid:,.2f}.")

    db.session.add(Bid(amount=amount, vehicle=vehicle, bidder=g.user))
    vehicle.current_bid = amount
    db.session.commit()
    flash("Tu oferta fue registrada.", "success")
    return redirect(url_for("auctions.vehicle_detail", vehicle_id=vehicle_id))


@auctions.get("/cuenta")
@login_required
def dashboard():
    my_bids = (
        Bid.query.filter_by(bidder_id=g.user.id)
        .order_by(Bid.created_at.desc())
        .all()
    )
    return render_template("account/dashboard.html", bids=my_bids)
