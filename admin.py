import re
import hashlib
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit

import click
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

from auctions import as_utc
from auth_utils import login_required, role_required
from extensions import db
from models import User, Vehicle
from werkzeug.utils import secure_filename

admin = Blueprint("admin", __name__, url_prefix="/admin")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
VIN_PATTERN = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$", re.IGNORECASE)
AUCTION_STATES = ("borrador", "programada", "activa", "cerrada", "cancelada")
STATE_TRANSITIONS = {
    "borrador": {"programada", "cancelada"},
    "programada": {"activa", "cancelada"},
    "activa": {"cerrada", "cancelada"},
    "cerrada": set(),
    "cancelada": set(),
}


def _render_auction_form(vehicle=None, status=200):
    fields = (
        "title", "year", "make", "model", "vin", "lot_number", "vehicle_type",
        "body_style", "mileage", "mileage_unit", "location", "condition_status",
        "title_status", "primary_damage", "damage_notes", "opening_bid",
        "minimum_increment", "currency", "auction_starts_at", "auction_ends_at",
        "image_url", "description",
    )
    values = {}
    for field in fields:
        default = ""
        if vehicle is not None:
            value = getattr(vehicle, "current_bid" if field == "opening_bid" else field, "")
            if field in {"auction_starts_at", "auction_ends_at"} and value:
                value = value.strftime("%Y-%m-%dT%H:%M")
            default = "" if value is None else str(value)
        values[field] = request.form.get(field, default)
    return render_template(
        "admin/auction_form.html",
        vehicle=vehicle,
        values=values,
        form_error=status >= 400,
    ), status


def _save_vehicle_image(upload):
    if not upload or not upload.filename:
        return None, None
    name = secure_filename(upload.filename)
    extension = Path(name).suffix.lower()
    allowed = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}
    if extension not in allowed:
        return None, "La imagen debe ser JPG, PNG, WEBP o GIF."
    content = upload.read(current_app.config["MAX_CONTENT_LENGTH"] + 1)
    if len(content) > current_app.config["MAX_CONTENT_LENGTH"]:
        return None, "La imagen no puede superar 5 MB."
    if not content:
        return None, "El archivo seleccionado está vacío."
    digest = hashlib.sha256(content).hexdigest()
    filename = f"{digest}{extension}"
    folder = Path(current_app.static_folder) / "uploads" / "vehicles"
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / filename
    if not destination.exists():
        destination.write_bytes(content)
    return url_for("static", filename=f"uploads/vehicles/{filename}"), None


def _parse_vehicle_form():
    data = {key: value.strip() for key, value in request.form.items()}
    try:
        year = int(data.get("year", ""))
        mileage = int(data.get("mileage", ""))
        opening_bid = Decimal(data.get("opening_bid", ""))
        minimum_increment = Decimal(data.get("minimum_increment", ""))
    except (ValueError, InvalidOperation):
        return None, "Revisa el año, el kilometraje y los valores de las ofertas."

    def parse_datetime(name):
        value = data.get(name, "")
        if not value:
            return None
        try:
            return datetime.strptime(value, "%Y-%m-%dT%H:%M").replace(
                tzinfo=timezone.utc
            )
        except ValueError:
            raise ValueError

    try:
        auction_starts_at = parse_datetime("auction_starts_at")
        auction_ends_at = parse_datetime("auction_ends_at")
    except ValueError:
        return None, "Las fechas de inicio y cierre no tienen un formato válido."

    title = data.get("title", "")
    make = data.get("make", "")
    model = data.get("model", "")
    location = data.get("location", "")
    vin = data.get("vin", "").upper() or None
    currency = data.get("currency", "").upper() or None
    mileage_unit = data.get("mileage_unit", "").lower() or None
    image_url = data.get("image_url", "") or None
    image_parts = urlsplit(image_url or "")

    if not title or len(title) > 160 or not make or len(make) > 80:
        return None, "El título y la marca son obligatorios y deben tener una longitud válida."
    if not model or len(model) > 100 or not location or len(location) > 120:
        return None, "El modelo y la ubicación son obligatorios y deben tener una longitud válida."
    if year < 1886 or year > datetime.now(timezone.utc).year + 1 or mileage < 0:
        return None, "El año o el kilometraje no son válidos."
    if (
        not opening_bid.is_finite()
        or not minimum_increment.is_finite()
        or opening_bid < 0
        or minimum_increment <= 0
        or opening_bid.as_tuple().exponent < -2
        or minimum_increment.as_tuple().exponent < -2
        or opening_bid >= Decimal("10000000000")
        or minimum_increment >= Decimal("10000000000")
    ):
        return None, "La oferta inicial y el incremento mínimo no son válidos."
    if vin and not VIN_PATTERN.fullmatch(vin):
        return None, "El VIN debe tener 17 caracteres válidos."
    if currency and not re.fullmatch(r"[A-Z]{3}", currency):
        return None, "La moneda debe indicarse con un código de tres letras."
    if mileage_unit and mileage_unit not in {"km", "mi"}:
        return None, "La unidad de kilometraje debe ser km o mi."
    if auction_starts_at and auction_ends_at and auction_starts_at >= auction_ends_at:
        return None, "La fecha de inicio debe ser anterior a la fecha de cierre."
    if image_url and (
        image_parts.scheme not in {"http", "https"} or not image_parts.netloc
    ):
        return None, "La imagen debe usar una URL HTTP o HTTPS válida."

    limits = {
        "lot_number": 64,
        "vehicle_type": 40,
        "body_style": 40,
        "primary_damage": 60,
        "condition_status": 30,
        "title_status": 30,
    }
    for field, maximum in limits.items():
        if len(data.get(field, "")) > maximum:
            return None, f"El campo {field.replace('_', ' ')} supera {maximum} caracteres."
    description = data.get("description", "")
    damage_notes = data.get("damage_notes", "")
    if len(description) > 10000 or len(damage_notes) > 5000:
        return None, "La descripción supera la longitud permitida."

    return {
        "title": title,
        "make": make,
        "model": model,
        "vin": vin,
        "lot_number": data.get("lot_number") or None,
        "vehicle_type": data.get("vehicle_type") or None,
        "body_style": data.get("body_style") or None,
        "year": year,
        "mileage": mileage,
        "mileage_unit": mileage_unit,
        "location": location,
        "condition_status": data.get("condition_status") or None,
        "title_status": data.get("title_status") or None,
        "primary_damage": data.get("primary_damage") or None,
        "damage_notes": damage_notes or None,
        "current_bid": opening_bid,
        "minimum_increment": minimum_increment,
        "currency": currency,
        "auction_starts_at": auction_starts_at,
        "auction_ends_at": auction_ends_at,
        "image_url": image_url,
        "description": description,
    }, None


@admin.get("/")
@login_required
@role_required("admin")
def dashboard():
    vehicles = Vehicle.query.order_by(Vehicle.created_at.desc(), Vehicle.id.desc()).all()
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin/dashboard.html", vehicles=vehicles, users=users)


@admin.route("/subastas/nueva", methods=["GET", "POST"])
@login_required
@role_required("admin")
def create_auction():
    if request.method == "GET":
        return _render_auction_form()
    values, error = _parse_vehicle_form()
    uploaded_url, upload_error = _save_vehicle_image(request.files.get("image_file"))
    error = error or upload_error
    if error:
        flash(error, "error")
        return _render_auction_form(status=400)
    if uploaded_url:
        values["image_url"] = uploaded_url
    vehicle = Vehicle(
        **values,
        status="borrador",
        review_status="approved",
        seller_id=None,
    )
    db.session.add(vehicle)
    db.session.commit()
    flash("Subasta creada como borrador.", "success")
    return redirect(url_for("admin.dashboard"))


@admin.route("/subastas/<int:vehicle_id>/editar", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_auction(vehicle_id):
    vehicle = db.get_or_404(Vehicle, vehicle_id)
    if request.method == "GET":
        return _render_auction_form(vehicle)
    values, error = _parse_vehicle_form()
    uploaded_url, upload_error = _save_vehicle_image(request.files.get("image_file"))
    error = error or upload_error
    if error:
        flash(error, "error")
        return _render_auction_form(vehicle, status=400)
    if vehicle.bids and any(
        values[key] != getattr(vehicle, key)
        for key in ("current_bid", "minimum_increment", "currency")
    ):
        abort(409, description="No se pueden cambiar importes o moneda después de recibir ofertas.")
    if uploaded_url:
        values["image_url"] = uploaded_url
    for key, value in values.items():
        setattr(vehicle, key, value)
    db.session.commit()
    flash("Subasta actualizada.", "success")
    return redirect(url_for("admin.dashboard"))


@admin.post("/subastas/<int:vehicle_id>/estado")
@login_required
@role_required("admin")
def transition_auction(vehicle_id):
    vehicle = db.get_or_404(Vehicle, vehicle_id)
    target = request.form.get("status", "")
    now = datetime.now(timezone.utc)
    if target not in AUCTION_STATES:
        abort(400, description="El estado solicitado no es válido.")
    if target not in STATE_TRANSITIONS.get(vehicle.status, set()):
        abort(409, description="La subasta no puede pasar desde su estado actual al solicitado.")
    if target == "programada":
        if (
            vehicle.auction_starts_at is None
            or vehicle.auction_ends_at is None
            or as_utc(vehicle.auction_starts_at) <= now
            or as_utc(vehicle.auction_starts_at) >= as_utc(vehicle.auction_ends_at)
        ):
            abort(409, description="Programa la subasta con una apertura futura anterior al cierre.")
    elif target == "activa":
        if (
            vehicle.auction_starts_at is None
            or vehicle.auction_ends_at is None
            or now < as_utc(vehicle.auction_starts_at)
            or now >= as_utc(vehicle.auction_ends_at)
        ):
            abort(409, description="La subasta solo se puede activar entre su apertura y su cierre.")
    elif target == "cerrada":
        if vehicle.auction_ends_at is None or now < as_utc(vehicle.auction_ends_at):
            abort(409, description="La subasta se puede cerrar al llegar su fecha de cierre.")

    vehicle.status = target
    db.session.commit()
    flash(f"Estado actualizado: {target}.", "success")
    return redirect(url_for("admin.dashboard"))


@admin.post("/subastas/<int:vehicle_id>/eliminar")
@login_required
@role_required("admin")
def delete_auction(vehicle_id):
    vehicle = db.get_or_404(Vehicle, vehicle_id)
    db.session.delete(vehicle)
    db.session.commit()
    flash("Subasta eliminada.", "success")
    return redirect(url_for("admin.dashboard"))


@admin.post("/usuarios/<int:user_id>/rol")
@login_required
@role_required("admin")
def update_user_role(user_id):
    user = db.get_or_404(User, user_id)
    role = request.form.get("role", "")
    if role not in {"admin", "client"}:
        abort(400, description="El rol solicitado no es válido.")
    if user.role == "admin" and role == "client":
        admin_count = User.query.filter_by(role="admin").count()
        if admin_count <= 1:
            abort(409, description="Debe permanecer al menos un administrador.")
    user.role = role
    user.is_admin = role == "admin"
    db.session.commit()
    flash("Rol de usuario actualizado.", "success")
    return redirect(url_for("admin.dashboard"))


@click.command("create-admin")
@click.option("--email", prompt=True)
@click.option("--name", prompt="Nombre")
@click.password_option(
    "--password",
    confirmation_prompt=True,
    help="La contraseña debe tener al menos 12 caracteres.",
)
def create_admin_command(email, name, password):
    """Crea una cuenta administrativa sin permitir registros públicos de admins."""
    email = email.strip().lower()
    name = name.strip()
    if not EMAIL_PATTERN.fullmatch(email):
        raise click.ClickException("Escribe un correo electrónico válido.")
    if not name or len(name) > 120:
        raise click.ClickException("El nombre es obligatorio y no debe superar 120 caracteres.")
    if len(password) < 12:
        raise click.ClickException("La contraseña debe tener al menos 12 caracteres.")
    if User.query.filter_by(email=email).first():
        raise click.ClickException("Ya existe una cuenta con ese correo.")

    user = User(name=name, email=email, role="admin", is_admin=True)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    click.echo(f"Administrador creado: {email}")
