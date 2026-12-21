import os

import click
from flask import Flask, render_template, request
from sqlalchemy import or_

from extensions import db
from models import Vehicle


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "local-development-key"),
        SQLALCHEMY_DATABASE_URI=os.environ.get(
            "DATABASE_URL",
            "postgresql+psycopg://postgres:postgres@localhost:5432/a_better_bid",
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    @app.context_processor
    def inject_current_year():
        from datetime import date

        return {"current_year": date.today().year}

    def search_vehicles(search, limit=None):
        query = Vehicle.query.filter_by(status="active")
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

    @app.get("/")
    def index():
        search = request.args.get("q", "").strip()
        vehicles = search_vehicles(search, limit=6)
        return render_template("index.html", vehicles=vehicles, search=search)

    @app.get("/vehiculos")
    def vehicles():
        search = request.args.get("q", "").strip()
        results = search_vehicles(search)
        return render_template("vehicles.html", vehicles=results, search=search)

    @app.cli.command("init-db")
    def init_db():
        """Crea las tablas de la aplicación en PostgreSQL."""
        with app.app_context():
            db.create_all()
        click.echo("Tablas creadas correctamente.")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
