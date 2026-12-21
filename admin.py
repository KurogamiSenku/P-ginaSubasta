import re
from datetime import datetime, timezone

import click
from flask import Blueprint, abort, flash, redirect, render_template, url_for

from auth_utils import admin_required
from auctions import as_utc
from extensions import db
from models import User, Vehicle

admin = Blueprint("admin", __name__, url_prefix="/admin")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@admin.get("/")
@admin_required
def dashboard():
    pending_vehicles = (
        Vehicle.query.filter_by(review_status="pending")
        .order_by(Vehicle.id.asc())
        .all()
    )
    users = User.query.order_by(User.created_at.desc()).limit(100).all()
    return render_template(
        "admin/dashboard.html", vehicles=pending_vehicles, users=users
    )


@admin.post("/vehiculos/<int:vehicle_id>/<action>")
@admin_required
def review_vehicle(vehicle_id, action):
    if action not in {"aprobar", "rechazar"}:
        abort(404)
    vehicle = db.get_or_404(Vehicle, vehicle_id)
    if vehicle.review_status != "pending":
        flash("Esta subasta ya fue revisada.", "error")
    elif action == "aprobar":
        if (
            vehicle.auction_ends_at is None
            or as_utc(vehicle.auction_ends_at) <= datetime.now(timezone.utc)
        ):
            flash("No se puede aprobar una subasta sin una fecha de cierre futura.", "error")
        else:
            vehicle.review_status = "approved"
            vehicle.status = "active"
            db.session.commit()
            flash("Subasta aprobada y publicada.", "success")
    else:
        vehicle.review_status = "rejected"
        vehicle.status = "draft"
        db.session.commit()
        flash("Subasta rechazada.", "success")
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
    if not EMAIL_PATTERN.fullmatch(email):
        raise click.ClickException("Escribe un correo electrónico válido.")
    if not name.strip() or len(name.strip()) > 120:
        raise click.ClickException("El nombre es obligatorio y no debe superar 120 caracteres.")
    if len(password) < 12:
        raise click.ClickException("La contraseña debe tener al menos 12 caracteres.")
    if User.query.filter_by(email=email).first():
        raise click.ClickException("Ya existe una cuenta con ese correo.")

    user = User(name=name.strip(), email=email, is_admin=True)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    click.echo(f"Administrador creado: {email}")
