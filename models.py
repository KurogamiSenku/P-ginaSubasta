from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from extensions import db


class Vehicle(db.Model):
    __tablename__ = "vehicles"
    __table_args__ = (
        CheckConstraint("year >= 1886", name="ck_vehicle_year"),
        CheckConstraint("mileage >= 0", name="ck_vehicle_mileage"),
        CheckConstraint("current_bid >= 0", name="ck_vehicle_current_bid"),
        CheckConstraint(
            "status IN ('active', 'sold', 'draft')",
            name="ck_vehicle_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    make: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    year: Mapped[int] = mapped_column(nullable=False)
    mileage: Mapped[int] = mapped_column(nullable=False, default=0)
    current_bid: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    location: Mapped[str] = mapped_column(String(120), nullable=False)
    image_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    auction_ends_at: Mapped[datetime | None] = mapped_column(nullable=True)
