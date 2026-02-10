"""
Router de mayoristas (wholesalers) - CRUD perfiles + catálogo + pedidos B2B.
Completamente separado del flujo B2C (Order/OrderItem).
"""
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models.wholesaler_profile import WholesalerProfile
from ..models.wholesale_order import (
    WholesaleOrder,
    WholesaleOrderItem,
    WS_STATUS_PENDING_REVIEW,
    ALL_WS_STATUSES,
)
from ..models.product import Product, ProductSizeStock
from ..schemas.wholesaler_schema import (
    WholesalerCreate,
    WholesalerUpdate,
    WholesalerOut,
    WholesalerListOut,
)
from ..schemas.wholesale_order_schema import (
    WholesaleOrderCreate,
    WholesaleOrderUpdate,
    WholesaleOrderOut,
    WholesaleOrderListOut,
    WholesaleCatalogProduct,
)
from ..dependencies import get_current_admin, get_current_wholesaler
from ..services.email_service import send_wholesaler_welcome_email

logger = logging.getLogger(__name__)

router = APIRouter(tags=["wholesalers"])


# ═══════════════════════════════════════════════════════════════════
# Admin Profile Endpoints (sin cambios respecto a Phase 1)
# ═══════════════════════════════════════════════════════════════════


@router.post("/admin/wholesalers", response_model=WholesalerOut)
async def create_wholesaler(
    data: WholesalerCreate,
    db: Session = Depends(get_db),
    admin: dict = Depends(get_current_admin),
):
    """Crea un perfil de mayorista."""
    existing = db.query(WholesalerProfile).filter(
        WholesalerProfile.user_email == data.email
    ).first()
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Ya existe un perfil mayorista para el email {data.email}"
        )

    profile = WholesalerProfile(
        user_email=data.email,
        club_name=data.club_name,
        cuit=data.cuit,
        contact_person=data.contact_person,
        phone=data.phone,
        address=data.address,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    logger.info(f"✅ Perfil mayorista creado para {data.email} (club: {data.club_name})")
    return profile


@router.get("/admin/wholesalers", response_model=List[WholesalerListOut])
async def list_wholesalers(
    db: Session = Depends(get_db),
    admin: dict = Depends(get_current_admin),
):
    """Lista todos los perfiles de mayoristas."""
    wholesalers = db.query(WholesalerProfile).order_by(
        WholesalerProfile.created_at.desc()
    ).all()
    return wholesalers


@router.get("/admin/wholesalers/{profile_id}", response_model=WholesalerOut)
async def get_wholesaler(
    profile_id: int,
    db: Session = Depends(get_db),
    admin: dict = Depends(get_current_admin),
):
    """Obtiene el detalle de un mayorista por ID de perfil."""
    profile = db.query(WholesalerProfile).filter(
        WholesalerProfile.id == profile_id
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Mayorista no encontrado")
    return profile


@router.patch("/admin/wholesalers/{profile_id}", response_model=WholesalerOut)
async def update_wholesaler(
    profile_id: int,
    data: WholesalerUpdate,
    db: Session = Depends(get_db),
    admin: dict = Depends(get_current_admin),
):
    """Edita un perfil de mayorista (actualización parcial)."""
    profile = db.query(WholesalerProfile).filter(
        WholesalerProfile.id == profile_id
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Mayorista no encontrado")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    logger.info(f"✅ Perfil mayorista {profile_id} actualizado: {list(update_data.keys())}")
    return profile


# ═══════════════════════════════════════════════════════════════════
# Wholesaler Own Endpoints
# ═══════════════════════════════════════════════════════════════════


@router.get("/wholesaler/me", response_model=WholesalerOut)
async def get_my_wholesaler_profile(
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_wholesaler),
):
    """Obtiene el perfil del mayorista autenticado."""
    profile = db.query(WholesalerProfile).filter(
        WholesalerProfile.user_email == user["email"]
    ).first()
    if not profile:
        raise HTTPException(
            status_code=404,
            detail="Perfil de mayorista no encontrado para este usuario"
        )
    return profile


# ═══════════════════════════════════════════════════════════════════
# Wholesale Catalog (productos con precios mayoristas)
# ═══════════════════════════════════════════════════════════════════


def _get_wholesaler_profile(db: Session, user: dict) -> WholesalerProfile:
    """Helper: obtiene el perfil del mayorista o lanza 404."""
    profile = db.query(WholesalerProfile).filter(
        WholesalerProfile.user_email == user["email"]
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Perfil mayorista no encontrado")
    if not profile.is_active:
        raise HTTPException(status_code=403, detail="Tu cuenta mayorista está desactivada")
    return profile


@router.get("/wholesaler/catalog", response_model=List[WholesaleCatalogProduct])
async def get_wholesale_catalog(
    q: Optional[str] = Query(None, description="Búsqueda por nombre o club"),
    category: Optional[str] = Query(None, description="Filtrar por categoría"),
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_wholesaler),
):
    """
    Catálogo de productos con precios mayoristas calculados.
    Precio mayorista = price_hincha * (1 - discount_percentage / 100)
    """
    profile = _get_wholesaler_profile(db, user)
    discount = profile.discount_percentage or 0.0

    query = db.query(Product).options(
        joinedload(Product.category),
        joinedload(Product.size_stocks),
    ).filter(Product.is_active == True)

    if q:
        search = f"%{q}%"
        query = query.filter(
            (Product.name.ilike(search)) | (Product.club_name.ilike(search))
        )
    if category:
        from ..models.product import Category
        query = query.join(Category).filter(Category.slug == category)

    products = query.order_by(Product.name).all()

    result = []
    for p in products:
        price_retail = p.price_hincha or p.price or 0
        price_wholesale = round(price_retail * (1 - discount / 100), 2)

        sizes = [
            {"size": ss.size, "stock": ss.stock}
            for ss in (p.size_stocks or [])
            if ss.stock > 0
        ]

        result.append(WholesaleCatalogProduct(
            id=p.id,
            name=p.name,
            slug=p.slug,
            description=p.description,
            club_name=p.club_name,
            gender=p.gender,
            category_name=p.category.name if p.category else None,
            preview_image_url=p.preview_image_url,
            image1_url=p.image1_url,
            price_retail=price_retail,
            price_wholesale=price_wholesale,
            discount_percentage=discount,
            sizes=sizes,
            is_active=p.is_active,
        ))

    return result


# ═══════════════════════════════════════════════════════════════════
# Wholesale Orders (CRUD para mayoristas)
# ═══════════════════════════════════════════════════════════════════


@router.post("/wholesaler/orders", response_model=WholesaleOrderOut)
async def create_wholesale_order(
    data: WholesaleOrderCreate,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_wholesaler),
):
    """Crea un nuevo pedido mayorista."""
    profile = _get_wholesaler_profile(db, user)

    if not data.items or len(data.items) == 0:
        raise HTTPException(status_code=400, detail="El pedido debe tener al menos un item")

    # Calcular total
    total = 0.0
    order_items = []
    for item in data.items:
        subtotal = round(item.quantity * item.unit_price, 2)
        total += subtotal
        order_items.append(WholesaleOrderItem(
            product_id=item.product_id,
            product_name=item.product_name,
            product_image_url=item.product_image_url,
            product_size=item.product_size,
            quantity=item.quantity,
            unit_price=item.unit_price,
            subtotal=subtotal,
        ))

    order = WholesaleOrder(
        wholesaler_profile_id=profile.id,
        status=WS_STATUS_PENDING_REVIEW,
        total_amount=round(total, 2),
        discount_percentage=profile.discount_percentage or 0.0,
        notes=data.notes,
        items=order_items,
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    logger.info(f"✅ Pedido mayorista {order.order_number} creado por {profile.club_name} (${total:.2f})")

    return _order_to_out(order, profile)


@router.get("/wholesaler/orders", response_model=List[WholesaleOrderListOut])
async def list_my_wholesale_orders(
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_wholesaler),
):
    """Lista los pedidos del mayorista autenticado."""
    profile = _get_wholesaler_profile(db, user)

    orders = db.query(WholesaleOrder).options(
        joinedload(WholesaleOrder.items),
    ).filter(
        WholesaleOrder.wholesaler_profile_id == profile.id
    ).order_by(WholesaleOrder.created_at.desc()).all()

    return [
        WholesaleOrderListOut(
            id=o.id,
            order_number=o.order_number,
            wholesaler_profile_id=o.wholesaler_profile_id,
            status=o.status,
            total_amount=o.total_amount,
            discount_percentage=o.discount_percentage,
            notes=o.notes,
            admin_notes=o.admin_notes,
            created_at=o.created_at,
            updated_at=o.updated_at,
            items_count=len(o.items),
            club_name=profile.club_name,
        )
        for o in orders
    ]


@router.get("/wholesaler/orders/{order_id}", response_model=WholesaleOrderOut)
async def get_my_wholesale_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_wholesaler),
):
    """Obtiene el detalle de un pedido del mayorista autenticado."""
    profile = _get_wholesaler_profile(db, user)

    order = db.query(WholesaleOrder).options(
        joinedload(WholesaleOrder.items),
    ).filter(
        WholesaleOrder.id == order_id,
        WholesaleOrder.wholesaler_profile_id == profile.id,
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    return _order_to_out(order, profile)


# ═══════════════════════════════════════════════════════════════════
# Admin Wholesale Orders
# ═══════════════════════════════════════════════════════════════════


@router.get("/admin/wholesale-orders", response_model=List[WholesaleOrderListOut])
async def admin_list_wholesale_orders(
    status: Optional[str] = Query(None, description="Filtrar por estado"),
    db: Session = Depends(get_db),
    admin: dict = Depends(get_current_admin),
):
    """Lista todos los pedidos mayoristas (vista admin)."""
    query = db.query(WholesaleOrder).options(
        joinedload(WholesaleOrder.items),
        joinedload(WholesaleOrder.wholesaler),
    )

    if status:
        query = query.filter(WholesaleOrder.status == status)

    orders = query.order_by(WholesaleOrder.created_at.desc()).all()

    return [
        WholesaleOrderListOut(
            id=o.id,
            order_number=o.order_number,
            wholesaler_profile_id=o.wholesaler_profile_id,
            status=o.status,
            total_amount=o.total_amount,
            discount_percentage=o.discount_percentage,
            notes=o.notes,
            admin_notes=o.admin_notes,
            created_at=o.created_at,
            updated_at=o.updated_at,
            items_count=len(o.items),
            club_name=o.wholesaler.club_name if o.wholesaler else None,
        )
        for o in orders
    ]


@router.get("/admin/wholesale-orders/{order_id}", response_model=WholesaleOrderOut)
async def admin_get_wholesale_order(
    order_id: int,
    db: Session = Depends(get_db),
    admin: dict = Depends(get_current_admin),
):
    """Obtiene el detalle de un pedido mayorista (vista admin)."""
    order = db.query(WholesaleOrder).options(
        joinedload(WholesaleOrder.items),
        joinedload(WholesaleOrder.wholesaler),
    ).filter(WholesaleOrder.id == order_id).first()

    if not order:
        raise HTTPException(status_code=404, detail="Pedido mayorista no encontrado")

    return _order_to_out(order, order.wholesaler)


@router.patch("/admin/wholesale-orders/{order_id}", response_model=WholesaleOrderOut)
async def admin_update_wholesale_order(
    order_id: int,
    data: WholesaleOrderUpdate,
    db: Session = Depends(get_db),
    admin: dict = Depends(get_current_admin),
):
    """Actualiza estado y/o notas de un pedido mayorista (aprobar, rechazar, avanzar)."""
    order = db.query(WholesaleOrder).options(
        joinedload(WholesaleOrder.items),
        joinedload(WholesaleOrder.wholesaler),
    ).filter(WholesaleOrder.id == order_id).first()

    if not order:
        raise HTTPException(status_code=404, detail="Pedido mayorista no encontrado")

    if data.status:
        if data.status not in ALL_WS_STATUSES:
            raise HTTPException(
                status_code=400,
                detail=f"Estado inválido. Valores permitidos: {', '.join(ALL_WS_STATUSES)}"
            )
        order.status = data.status

    if data.admin_notes is not None:
        order.admin_notes = data.admin_notes

    db.commit()
    db.refresh(order)
    logger.info(f"✅ Pedido mayorista {order.order_number} actualizado a {order.status}")

    return _order_to_out(order, order.wholesaler)


# ═══════════════════════════════════════════════════════════════════
# Email Endpoint
# ═══════════════════════════════════════════════════════════════════


@router.post("/admin/wholesalers/{profile_id}/send-welcome-email")
async def send_welcome_email(
    profile_id: int,
    password: str,
    db: Session = Depends(get_db),
    admin: dict = Depends(get_current_admin),
):
    """Envía el email de bienvenida con credenciales al mayorista."""
    profile = db.query(WholesalerProfile).filter(
        WholesalerProfile.id == profile_id
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Mayorista no encontrado")

    login_url = "https://gepesport.com/login"
    success = await send_wholesaler_welcome_email(
        email=profile.user_email,
        club_name=profile.club_name,
        password=password,
        login_url=login_url,
    )

    if not success:
        raise HTTPException(
            status_code=500,
            detail="No se pudo enviar el email de bienvenida"
        )

    return {"message": "Email de bienvenida enviado correctamente"}


# ═══════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════


def _order_to_out(order: WholesaleOrder, profile: WholesalerProfile) -> WholesaleOrderOut:
    """Convierte un WholesaleOrder ORM a WholesaleOrderOut schema."""
    return WholesaleOrderOut(
        id=order.id,
        order_number=order.order_number,
        wholesaler_profile_id=order.wholesaler_profile_id,
        status=order.status,
        total_amount=order.total_amount,
        discount_percentage=order.discount_percentage,
        notes=order.notes,
        admin_notes=order.admin_notes,
        created_at=order.created_at,
        updated_at=order.updated_at,
        items=[
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product_name,
                "product_image_url": item.product_image_url,
                "product_size": item.product_size,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": item.subtotal,
            }
            for item in order.items
        ],
        club_name=profile.club_name if profile else None,
        contact_person=profile.contact_person if profile else None,
    )

