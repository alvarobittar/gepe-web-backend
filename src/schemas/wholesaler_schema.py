"""
Pydantic schemas para el módulo de mayoristas (wholesalers).
"""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime


class WholesalerCreate(BaseModel):
    """Schema para crear un perfil mayorista."""
    email: EmailStr
    club_name: str = Field(..., min_length=2, max_length=255)
    cuit: str = Field(..., min_length=7, max_length=20)
    contact_person: str = Field(..., min_length=2, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    address: Optional[str] = Field(None, max_length=500)


class WholesalerUpdate(BaseModel):
    """Schema para actualizar un perfil mayorista (todos los campos opcionales)."""
    club_name: Optional[str] = Field(None, min_length=2, max_length=255)
    cuit: Optional[str] = Field(None, min_length=7, max_length=20)
    contact_person: Optional[str] = Field(None, min_length=2, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    address: Optional[str] = Field(None, max_length=500)
    discount_percentage: Optional[float] = Field(None, ge=0, le=100)
    is_active: Optional[bool] = None


class WholesalerOut(BaseModel):
    """Schema de respuesta con datos completos del mayorista."""
    id: int
    user_email: str
    club_name: str
    cuit: str
    contact_person: str
    phone: Optional[str] = None
    address: Optional[str] = None
    discount_percentage: float = 0.0
    is_active: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class WholesalerListOut(BaseModel):
    """Schema ligero para listar mayoristas."""
    id: int
    user_email: str
    club_name: str
    cuit: str
    contact_person: str
    is_active: bool = True
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
