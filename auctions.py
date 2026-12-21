from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from sqlalchemy import or_, select

from auth_utils import login_required
from extensions import db
from models import Bid, Vehicle

auctions = Blueprint("auctions", __name__)


def utc_now():
    return datetime.now(timezone.utc)


def as_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def find_vehicles(search, limit=None):
    query = Vehicle.query.filter_by(status="active", review_status="approved")
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Vehicle.make.ilike(pattern),
                Vehicle.model.ilike(pattern),
                Vehicle.title.ilike(pattern),
                Vehicle.location.ilike(pattern),
            )
        )
    query = query.order_by(Vehicle.auction_ends_at.asc().nullslast())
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


@auctions.get("/vehiculos/<int:vehicle_id>")
def vehicle_detail(vehicle_id):
    vehicle = db.get_or_404(Vehicle, vehicle_id)
    if vehicle.review_status != "approved" or vehicle.status not in {"active", "sold"}:
        if g.user is None or (
            not g.user.is_admin and vehicle.seller_id != g.user.id
        ):
            abort(404)
    next_bid = vehicle.current_bid + vehicle.minimum_increment
    auction_open = (
        vehicle.status == "active"
        and vehicle.review_status == "approved"
        and vehicle.auction_ends_at is not None
        and as_utc(vehicle.auction_ends_at) > utc_now()
    )
    return render_template(
        "auctions/detail.html",
        vehicle=vehicle,
        next_bid=next_bid,
        auction_open=auction_open,
    )


@auctions.route("/vender/vehiculos/nuevo", methods=["GET", "POST"])
@login_required
def create_vehicle():
    if request.method == "POST":
        try:
            year = int(request.form.get("year", ""))
            mileage = int(request.form.get("mileage", ""))
            opening_bid = Decimal(request.form.get("opening_bid", ""))
            minimum_increment = Decimal(request.form.get("minimum_increment", ""))
            auction_ends_at = datetime.strptime(
                request.form.get("auction_ends_at", ""),
                "%Y-%m-%dT%H:%M",
            ).replace(tzinfo=timezone.utc)
        except (ValueError, InvalidOperation):
            flash("Revisa el año, kilometraje, precios y fecha de cierre.", "error")
            return render_template("auctions/create.html")

        title = request.form.get("title", "").strip()
        make = request.form.get("make", "").strip()
        model = request.form.get("model", "").strip()
        location = request.form.get("location", "").strip()
        description = request.form.get("description", "").strip()
        image_url = request.form.get("image_url", "").strip() or None
        parsed_image_url = urlsplit(image_url or "")

        if not title or len(title) > 160 or not make or len(make) > 80:
            flash("Completa un título y una marca válidos.", "error")
        elif not model or len(model) > 100 or not location or len(location) > 120:
            flash("Completa el modelo y la ubicación.", "error")
        elif year < 1886 or year > utc_now().year + 1 or mileage < 0:
            flash("El año o el kilometraje no son válidos.", "error")
        elif (
            not opening_bid.is_finite()
            or not minimum_increment.is_finite()
            or opening_bid <= 0
            or minimum_increment <= 0
            or opening_bid.as_tuple().exponent < -2
            or minimum_increment.as_tuple().exponent < -2
            or opening_bid >= Decimal("10000000000")
            or minimum_increment >= Decimal("10000000000")
        ):
            flash("La oferta inicial y el incremento deben ser importes válidos.", "error")
        elif auction_ends_at <= utc_now():
            flash("La fecha de cierre debe ser futura (se interpreta como UTC).", "error")
        elif image_url and (
            parsed_image_url.scheme not in {"http", "https"} or not parsed_image_url.netloc
        ):
            flash("La imagen debe usar una dirección HTTP o HTTPS válida.", "error")
        elif len(description) > 10000:
            flash("La descripción no puede superar 10 000 caracteres.", "error")
        else:
            vehicle = Vehicle(
                title=title,
                description=description,
                make=make,
                model=model,
                year=year,
                mileage=mileage,
                current_bid=opening_bid,
                minimum_increment=minimum_increment,
                location=location,
                image_url=image_url,
                auction_ends_at=auction_ends_at,
                seller_id=g.user.id,
                status="draft",
                review_status="pending",
            )
            db.session.add(vehicle)
            db.session.commit()
            flash("Subasta enviada. Se publicará cuando el administrador la apruebe.", "success")
            return redirect(url_for("auctions.dashboard"))

    return render_template("auctions/create.html")


@auctions.post("/vehiculos/<int:vehicle_id>/ofertas")
@login_required
def place_bid(vehicle_id):
    vehicle = db.session.execute(
        select(Vehicle)
        .where(Vehicle.id == vehicle_id)
        .with_for_update()
    ).scalar_one_or_none()
    if vehicle is None:
        abort(404)

    if vehicle.seller_id == g.user.id:
        flash("No puedes ofertar en tu propia subasta.", "error")
        return redirect(url_for("auctions.vehicle_detail", vehicle_id=vehicle_id))
    if (
        vehicle.status != "active"
        or vehicle.review_status != "approved"
        or vehicle.auction_ends_at is None
        or as_utc(vehicle.auction_ends_at) <= utc_now()
    ):
        flash("Esta subasta no está abierta para recibir ofertas.", "error")
        return redirect(url_for("auctions.vehicle_detail", vehicle_id=vehicle_id))

    try:
        amount = Decimal(request.form.get("amount", ""))
    except InvalidOperation:
        amount = Decimal("NaN")

    minimum_bid = vehicle.current_bid + vehicle.minimum_increment
    if (
        not amount.is_finite()
        or amount < minimum_bid
        or amount.as_tuple().exponent < -2
        or amount >= Decimal("10000000000")
    ):
        flash(f"La oferta mínima válida es ${minimum_bid:,.2f}.", "error")
        return redirect(url_for("auctions.vehicle_detail", vehicle_id=vehicle_id))

    db.session.add(Bid(amount=amount, vehicle=vehicle, bidder=g.user))
    vehicle.current_bid = amount
    db.session.commit()
    flash("Tu oferta fue registrada.", "success")
    return redirect(url_for("auctions.vehicle_detail", vehicle_id=vehicle_id))


@auctions.get("/cuenta")
@login_required
def dashboard():
    my_vehicles = (
        Vehicle.query.filter_by(seller_id=g.user.id)
        .order_by(Vehicle.id.desc())
        .all()
    )
    my_bids = Bid.query.filter_by(bidder_id=g.user.id).order_by(Bid.created_at.desc()).all()
    return render_template(
        "account/dashboard.html", vehicles=my_vehicles, bids=my_bids
    )
