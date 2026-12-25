import re
from urllib.parse import urlsplit

from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for

from extensions import db
from models import User
from mail_service import get_admin_settings, queue_mail

auth = Blueprint("auth", __name__)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@auth.route("/registro", methods=["GET", "POST"])
def register():
    if g.user is not None:
        return redirect(url_for("auctions.dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        errors = []

        if not name or len(name) > 120:
            errors.append("Escribe tu nombre (máximo 120 caracteres).")
        if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
            errors.append("Escribe un correo electrónico válido.")
        if User.query.filter_by(email=email).first():
            errors.append("Ya existe una cuenta con ese correo.")
        if len(password) < 12:
            errors.append("La contraseña debe tener al menos 12 caracteres.")
        if len(password) > 256:
            errors.append("La contraseña es demasiado larga.")

        if errors:
            for error in errors:
                flash(error, "error")
        else:
            user = User(name=name, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            session.clear()
            session["user_id"] = user.id
            queue_mail(
                user.email,
                f"Bienvenido a {current_app.config['SITE_NAME']}",
                "Tu cuenta está lista",
                [
                    "Ya puedes explorar vehículos, hacer ofertas y guardar tus favoritos.",
                    "En «Mi cuenta» verás si vas ganando cada subasta en la que participes.",
                ],
            )
            flash("Tu cuenta está lista. Puedes explorar vehículos y contactar al administrador.", "success")
            destination = request.args.get("next", "")
            parsed_destination = urlsplit(destination)
            if (
                destination.startswith("/")
                and not destination.startswith("//")
                and not parsed_destination.netloc
            ):
                return redirect(destination)
            return redirect(url_for("auctions.dashboard"))

    return render_template("auth/register.html")


@auth.route("/iniciar-sesion", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for("auctions.dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            flash("Correo o contraseña incorrectos.", "error")
        else:
            session.clear()
            session["user_id"] = user.id
            recipient = get_admin_settings().contact_email
            if recipient:
                queue_mail(
                    recipient,
                    f"Inicio de sesión en {current_app.config['SITE_NAME']}",
                    "Actividad de inicio de sesión",
                    [
                        f"{user.name} inició sesión en la plataforma.",
                        f"Correo del usuario: {user.email}",
                    ],
                )
            destination = request.args.get("next", "")
            parsed_destination = urlsplit(destination)
            if (
                destination.startswith("/")
                and not destination.startswith("//")
                and not parsed_destination.netloc
            ):
                return redirect(destination)
            endpoint = "admin.dashboard" if user.role == "admin" else "auctions.dashboard"
            return redirect(url_for(endpoint))

    return render_template("auth/login.html")


@auth.post("/cerrar-sesion")
def logout():
    session.clear()
    flash("Has cerrado sesión.", "success")
    return redirect(url_for("auctions.index"))
