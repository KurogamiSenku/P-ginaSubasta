from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, g, redirect, render_template, request, url_for
from sqlalchemy import or_, select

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


def find_vehicles(search, limit=None):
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
    query = query.order_by(Vehicle.auction_ends_at.asc())
    if limit is not None:
        query = query.limit(limit)
    return query.all()


@auctions.get("/")
def index():
    search = request.args.get("q", "").strip()
    return render_template(
        "index.html", vehicles=find_vehicles(search, limit=6), search=search
    )


@auctions.get("/vehiculos")
def vehicles():
    search = request.args.get("q", "").strip()
    return render_template(
        "vehicles.html", vehicles=find_vehicles(search), search=search
    )


@auctions.get("/subastas-en-vivo")
def live_auctions():
    return render_template("live_auctions.html")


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
