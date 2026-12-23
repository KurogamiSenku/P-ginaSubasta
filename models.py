from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    false,
    func,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db


class User(db.Model):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(
        String(16), nullable=False, default="client", server_default="client"
    )
    is_admin: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    vehicles: Mapped[list["Vehicle"]] = relationship(back_populates="seller")
    bids: Mapped[list["Bid"]] = relationship(back_populates="bidder")

    __table_args__ = (
        CheckConstraint("role IN ('admin', 'client')", name="ck_user_role"),
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Vehicle(db.Model):
    __tablename__ = "vehicles"
    __table_args__ = (
        CheckConstraint("year >= 1886", name="ck_vehicle_year"),
        CheckConstraint("mileage >= 0", name="ck_vehicle_mileage"),
        CheckConstraint("current_bid >= 0", name="ck_vehicle_current_bid"),
        CheckConstraint("minimum_increment > 0", name="ck_vehicle_minimum_increment"),
        CheckConstraint(
            "auction_starts_at IS NULL OR auction_ends_at IS NULL "
            "OR auction_starts_at < auction_ends_at",
            name="ck_vehicle_auction_window",
        ),
        CheckConstraint(
            "status IN ('borrador', 'programada', 'activa', 'cerrada', 'cancelada')",
            name="ck_vehicle_status",
        ),
        Index("ix_vehicles_vin", "vin", unique=True),
        Index("ix_vehicles_lot_number", "lot_number"),
        Index("ix_vehicles_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    make: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    vin: Mapped[str | None] = mapped_column(String(17), nullable=True)
    lot_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    vehicle_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    body_style: Mapped[str | None] = mapped_column(String(40), nullable=True)
    primary_damage: Mapped[str | None] = mapped_column(String(60), nullable=True)
    damage_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    condition_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    title_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    year: Mapped[int] = mapped_column(nullable=False)
    mileage: Mapped[int] = mapped_column(
        nullable=False, default=0, server_default=text("0")
    )
    current_bid: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=0, server_default=text("0")
    )
    minimum_increment: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=25, server_default=text("25")
    )
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    mileage_unit: Mapped[str | None] = mapped_column(String(8), nullable=True)
    location: Mapped[str] = mapped_column(String(120), nullable=False)
    image_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="borrador", server_default="borrador"
    )
    review_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="pending", server_default="pending"
    )
    auction_ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    auction_starts_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    seller_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    seller: Mapped[User | None] = relationship(back_populates="vehicles")
    bids: Mapped[list["Bid"]] = relationship(
        back_populates="vehicle",
        order_by="Bid.created_at.desc()",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    images: Mapped[list["VehicleImage"]] = relationship(
        back_populates="vehicle",
        order_by="VehicleImage.position, VehicleImage.id",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def leading_bid(self) -> "Bid | None":
        """Oferta más alta; al cerrar la subasta, es la ganadora."""
        return max(self.bids, key=lambda bid: bid.amount, default=None)

    @property
    def next_bid(self) -> Decimal:
        """Monto mínimo aceptado: la primera oferta puede igualar el precio inicial."""
        if not self.bids and self.current_bid > 0:
            return self.current_bid
        return self.current_bid + self.minimum_increment


class VehicleImage(db.Model):
    __tablename__ = "vehicle_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_url: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int] = mapped_column(nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    vehicle: Mapped[Vehicle] = relationship(back_populates="images")


class ContactRequest(db.Model):
    """Mensajes para el administrador: propuestas de venta y consultas."""

    __tablename__ = "contact_requests"
    __table_args__ = (
        CheckConstraint("kind IN ('venta', 'consulta')", name="ck_contact_request_kind"),
        CheckConstraint(
            "status IN ('nueva', 'contactada', 'cerrada')",
            name="ck_contact_request_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="nueva", server_default="nueva"
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(40))
    make: Mapped[str | None] = mapped_column(String(80))
    model: Mapped[str | None] = mapped_column(String(100))
    year: Mapped[int | None] = mapped_column()
    mileage: Mapped[int | None] = mapped_column()
    location: Mapped[str | None] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    vehicle_id: Mapped[int | None] = mapped_column(
        ForeignKey("vehicles.id", ondelete="SET NULL")
    )
    vehicle: Mapped[Vehicle | None] = relationship()


class AdminSettings(db.Model):
    __tablename__ = "admin_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(
        String(120), nullable=False, default="A Better Bid"
    )
    contact_email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(40))
    whatsapp: Mapped[str | None] = mapped_column(String(40))
    address: Mapped[str | None] = mapped_column(String(255))
    signature: Mapped[str | None] = mapped_column(Text)
    smtp_host: Mapped[str | None] = mapped_column(String(255))
    smtp_port: Mapped[int | None] = mapped_column(nullable=True)
    smtp_user: Mapped[str | None] = mapped_column(String(254))
    smtp_password: Mapped[str | None] = mapped_column(String(255))
    smtp_use_tls: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )


class Bid(db.Model):
    __tablename__ = "bids"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_bid_amount"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bidder_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )
    vehicle: Mapped[Vehicle] = relationship(back_populates="bids")
    bidder: Mapped[User] = relationship(back_populates="bids")
