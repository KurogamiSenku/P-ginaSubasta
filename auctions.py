from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, g, redirect, render_template, request, url_for
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from auth_utils import login_required, role_required
from extensions import db
from models import Bid, Vehicle
from mail_service import send_mail, signed_message_body

auctions = Blueprint("auctions", __name__)


def utc_now():
    return datetime.now(timezone.utc)


def as_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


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
        query = query.filter(Vehicle.vehicle_type.ilike(vehicle_type))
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
        query = query.filter(Vehicle.location.ilike(f"%, {state}%"))
    query = query.order_by(Vehicle.auction_ends_at.asc())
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
        "mercedes-benz": "mercedes",
        "mini": "mini",
        "mitsubishi": "mitsubishi",
        "nissan": "nissan",
        "porsche": "porsche",
        "ram": "ram",
        "subaru": "subaru",
        "tesla": "tesla",
        "toyota": "toyota",
        "volkswagen": "volkswagen",
    }

    return render_template(
        "index.html",
        vehicles=find_vehicles(search, limit=6),
        search=search,
        upcoming_auctions=upcoming_auctions,
        body_styles=body_styles,
        makes=counts_by(Vehicle.make, 24),
        vehicle_types=counts_by(Vehicle.vehicle_type, 12),
        location_counts=location_counts,
        state_counts=state_counts[:24],
        make_logo_slugs=make_logo_slugs,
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
    )


@auctions.get("/subastas-en-vivo")
def live_auctions():
    return render_template("live_auctions.html")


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
    is_admin = g.user is not None and g.user.role == "admin"
    auction_open = is_publicly_available(vehicle)
    if not is_admin and not auction_open:
        abort(404)
    next_bid = vehicle.current_bid + vehicle.minimum_increment
    return render_template(
        "auctions/detail.html",
        vehicle=vehicle,
        next_bid=next_bid,
        auction_open=auction_open,
    )


@auctions.post("/vehiculos/<int:vehicle_id>/contactar")
@login_required
def contact_administrator(vehicle_id):
    vehicle = db.get_or_404(Vehicle, vehicle_id)
    message = request.form.get("message", "").strip()
    if not message or len(message) > 5000:
        abort(400, description="Escribe un mensaje válido de máximo 5000 caracteres.")

    from mail_service import get_admin_settings

    settings = get_admin_settings()
    recipient = settings.contact_email
    if not recipient:
        flash("El administrador todavía no configuró su correo profesional.", "error")
        return redirect(url_for("auctions.vehicle_detail", vehicle_id=vehicle_id))

    admin_body = signed_message_body(
        f"Hola {settings.display_name},",
        f"{g.user.name} ({g.user.email}) quiere hablar contigo sobre:\n"
        f"{vehicle.year} {vehicle.make} {vehicle.model} - {vehicle.title}\n\n"
        f"Mensaje:\n{message}",
    )
    sent, mail_error = send_mail(
        recipient,
        f"Consulta sobre {vehicle.title}",
        admin_body,
    )
    if sent:
        confirmation = signed_message_body(
            f"Hola {g.user.name},",
            f"Recibimos tu consulta sobre {vehicle.title}. "
            f"El administrador se pondrá en contacto contigo.",
        )
        send_mail(g.user.email, f"Consulta recibida: {vehicle.title}", confirmation)
        flash("Tu mensaje fue enviado al administrador.", "success")
    else:
        flash(mail_error or "No se pudo enviar el mensaje.", "error")
    return redirect(url_for("auctions.vehicle_detail", vehicle_id=vehicle_id))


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

    minimum_bid = vehicle.current_bid + vehicle.minimum_increment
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
