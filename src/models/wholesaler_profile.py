"""
Modelo WholesalerProfile - Perfil de mayorista (club de fútbol)
Relacionado a un User de Better Auth via user_email.
"""
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime
from sqlalchemy.sql import func

from ..database import Base


class WholesalerProfile(Base):
    __tablename__ = "wholesaler_profiles"

    id = Column(Integer, primary_key=True, index=True)
    # Email del usuario en Better Auth (link sin FK porque BA usa IDs string)
    user_email = Column(String(255), unique=True, nullable=False, index=True)
    club_name = Column(String(255), nullable=False)
    cuit = Column(String(20), nullable=False)
    contact_person = Column(String(255), nullable=False)
    phone = Column(String(50), nullable=True)
    address = Column(String(500), nullable=True)
    discount_percentage = Column(Float, default=0.0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
