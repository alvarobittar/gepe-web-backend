"""
Modelo WholesaleOrder - Pedidos mayoristas (B2B).
Completamente separado del modelo Order (B2C) para evitar interferencias.
"""
import string
import random
from sqlalchemy import Column, Integer, String, Float, Text, ForeignKey, DateTime, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from ..database import Base


# ── Wholesale order statuses ──────────────────────────────────────
WS_STATUS_PENDING_REVIEW = "PENDING_REVIEW"     # Recién creado, esperando revisión del admin
WS_STATUS_APPROVED = "APPROVED"                  # Aprobado por admin
WS_STATUS_IN_PRODUCTION = "IN_PRODUCTION"        # En producción
WS_STATUS_READY = "READY"                        # Listo para entrega/envío
WS_STATUS_DELIVERED = "DELIVERED"                 # Entregado
WS_STATUS_REJECTED = "REJECTED"                  # Rechazado por admin
WS_STATUS_CANCELLED = "CANCELLED"                # Cancelado por mayorista

ALL_WS_STATUSES = [
    WS_STATUS_PENDING_REVIEW,
    WS_STATUS_APPROVED,
    WS_STATUS_IN_PRODUCTION,
    WS_STATUS_READY,
    WS_STATUS_DELIVERED,
    WS_STATUS_REJECTED,
    WS_STATUS_CANCELLED,
]


def _generate_ws_order_number() -> str:
    """Genera un número de pedido mayorista único: WS-XXXXXX"""
    chars = string.ascii_uppercase + string.digits
    code = "".join(random.choices(chars, k=6))
    return f"WS-{code}"


class WholesaleOrder(Base):
    __tablename__ = "wholesale_orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(20), unique=True, nullable=False, index=True, default=_generate_ws_order_number)

    # Relación con mayorista
    wholesaler_profile_id = Column(Integer, ForeignKey("wholesaler_profiles.id"), nullable=False, index=True)

    # Estado del pedido
    status = Column(String(50), default=WS_STATUS_PENDING_REVIEW, nullable=False, index=True)

    # Totales
    total_amount = Column(Float, default=0.0)
    discount_percentage = Column(Float, default=0.0)  # Snapshot del descuento al momento del pedido

    # Notas
    notes = Column(Text, nullable=True)           # Notas del mayorista
    admin_notes = Column(Text, nullable=True)     # Notas del admin (motivo rechazo, etc.)

    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    items = relationship("WholesaleOrderItem", back_populates="order", cascade="all, delete-orphan")
    wholesaler = relationship("WholesalerProfile", backref="orders")


class WholesaleOrderItem(Base):
    __tablename__ = "wholesale_order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("wholesale_orders.id"), nullable=False)

    product_id = Column(Integer, nullable=True)  # Referencia al producto (puede ser NULL si se elimina)
    product_name = Column(String(255), nullable=False)
    product_image_url = Column(String(500), nullable=True)
    product_size = Column(String(50), nullable=True)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)   # Precio mayorista unitario al momento del pedido
    subtotal = Column(Float, nullable=False)     # quantity * unit_price

    # Relationship
    order = relationship("WholesaleOrder", back_populates="items")
