import os
import secrets
from datetime import date, timedelta

from flask import Flask, g, render_template, session
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import HTTPException

from admin import admin, create_admin_command
from auth import auth
from demo_data import seed_demo_command
from auctions import DAMAGE_MENU, as_utc, auctions, to_local, utc_now
from extensions import csrf, db, migrate
from models import Favorite, User
from mail_service import get_admin_settings


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=os.environ.get(
            "DATABASE_URL",
            "postgresql+psycopg://postgres:postgres@localhost:5432/a_better_bid",
        ),
        SITE_NAME=os.environ.get("SITE_NAME") or "A Better Bid",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SITE_TIMEZONE=os.environ.get("SITE_TIMEZONE") or "America/Bogota",
        SITE_TIMEZONE_LABEL=os.environ.get("SITE_TIMEZONE_LABEL") or "Colombia",
        UPLOAD_FOLDER=os.path.join(app.static_folder, "uploads", "vehicles"),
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
    app.cli.add_command(seed_demo_command)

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

    @app.template_filter("local_time")
    def local_time(value):
        return to_local(value).strftime("%d/%m/%Y %H:%M")

    @app.template_filter("closes_today")
    def closes_today(value):
        return as_utc(value) <= utc_now() + timedelta(hours=24)

    @app.template_filter("utc_iso")
    def utc_iso(value):
        return as_utc(value).isoformat(timespec="seconds")

    @app.context_processor
    def inject_template_values():
        def favorite_ids():
            if "favorite_ids" not in g:
                user = g.get("user")
                g.favorite_ids = {
                    item.vehicle_id for item in Favorite.query.filter_by(user_id=user.id)
                } if user else set()
            return g.favorite_ids

        return {
            "site_name": app.config["SITE_NAME"],
            "favorite_ids": favorite_ids,
            "damage_menu": DAMAGE_MENU,
            "timezone_label": app.config["SITE_TIMEZONE_LABEL"],
            "current_year": date.today().year,
            "current_user": g.get("user"),
            "professional_settings": get_admin_settings(),
        }

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
