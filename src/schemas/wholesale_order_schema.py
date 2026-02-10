"""
Schemas para pedidos mayoristas (B2B).
"""
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


# ── Item schemas ──────────────────────────────────────────────────

class WholesaleOrderItemCreate(BaseModel):
    product_id: int
    product_name: str
    product_image_url: Optional[str] = None
    product_size: Optional[str] = None
    quantity: int
    unit_price: float


class WholesaleOrderItemOut(BaseModel):
    id: int
    product_id: Optional[int]
    product_name: str
    product_image_url: Optional[str] = None
    product_size: Optional[str] = None
    quantity: int
    unit_price: float
    subtotal: float

    class Config:
        from_attributes = True


# ── Order schemas ─────────────────────────────────────────────────

class WholesaleOrderCreate(BaseModel):
    """Payload que envía el mayorista al crear un pedido."""
    items: List[WholesaleOrderItemCreate]
    notes: Optional[str] = None


class WholesaleOrderUpdate(BaseModel):
    """Payload del admin para actualizar estado / notas."""
    status: Optional[str] = None
    admin_notes: Optional[str] = None


class WholesaleOrderOut(BaseModel):
    id: int
    order_number: str
    wholesaler_profile_id: int
    status: str
    total_amount: float
    discount_percentage: float
    notes: Optional[str] = None
    admin_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    items: List[WholesaleOrderItemOut]

    # Info del mayorista (populated via join)
    club_name: Optional[str] = None
    contact_person: Optional[str] = None

    class Config:
        from_attributes = True


class WholesaleOrderListOut(BaseModel):
    id: int
    order_number: str
    wholesaler_profile_id: int
    status: str
    total_amount: float
    discount_percentage: float
    notes: Optional[str] = None
    admin_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    items_count: int = 0
    club_name: Optional[str] = None

    class Config:
        from_attributes = True


# ── Catalog schema ────────────────────────────────────────────────

class WholesaleCatalogProduct(BaseModel):
    """Producto con precio mayorista calculado."""
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    club_name: Optional[str] = None
    gender: Optional[str] = None
    category_name: Optional[str] = None
    preview_image_url: Optional[str] = None
    image1_url: Optional[str] = None
    price_retail: float       # Precio retail (price_hincha)
    price_wholesale: float    # Precio con descuento mayorista
    discount_percentage: float
    sizes: List[dict] = []    # [{size: "M", stock: 5}, ...]
    is_active: bool = True
