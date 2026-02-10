"""
Dependencies de autenticación para FastAPI.
Valida sesiones de Better Auth leyendo cookies y consultando las tablas 'session' y 'user'.
"""
import logging
from datetime import datetime, timezone
from fastapi import Request, HTTPException, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from .database import get_db

logger = logging.getLogger(__name__)


async def get_current_user(request: Request, db: Session = Depends(get_db)) -> dict:
    """
    Extrae el usuario actual de la sesión de Better Auth.
    Lee la cookie 'better-auth.session_token', busca en la tabla 'session',
    y retorna los datos del usuario desde la tabla 'user'.
    """
    # Better Auth usa esta cookie para sesiones
    session_token = request.cookies.get("better-auth.session_token")
    
    if not session_token:
        # También intentar con header Authorization Bearer
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            session_token = auth_header[7:]
    
    if not session_token:
        raise HTTPException(status_code=401, detail="No autenticado: cookie de sesión no encontrada")
    
    # El token puede tener formato "token.signature", tomamos solo el token
    token_value = session_token.split(".")[0] if "." in session_token else session_token

    try:
        # Buscar sesión en la tabla 'session' de Better Auth
        session_result = db.execute(
            text("SELECT \"userId\", \"expiresAt\" FROM session WHERE token = :token"),
            {"token": token_value}
        ).fetchone()
        
        if not session_result:
            raise HTTPException(status_code=401, detail="Sesión inválida o expirada")
        
        user_id, expires_at = session_result
        
        # Verificar expiración
        if expires_at:
            # expires_at puede ser string o datetime según la BD
            if isinstance(expires_at, str):
                try:
                    exp_dt = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
                except ValueError:
                    exp_dt = None
            else:
                exp_dt = expires_at
            
            if exp_dt and exp_dt.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
                raise HTTPException(status_code=401, detail="Sesión expirada")
        
        # Buscar usuario en la tabla 'user' de Better Auth
        user_result = db.execute(
            text("SELECT id, email, name, role FROM user WHERE id = :id"),
            {"id": user_id}
        ).fetchone()
        
        if not user_result:
            raise HTTPException(status_code=401, detail="Usuario no encontrado")
        
        return {
            "id": user_result[0],
            "email": user_result[1],
            "name": user_result[2],
            "role": user_result[3] or "cliente",
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error al validar sesión: {e}")
        raise HTTPException(status_code=401, detail="Error al validar sesión")


async def get_current_admin(
    user: dict = Depends(get_current_user),
) -> dict:
    """Requiere que el usuario tenga role = 'admin'."""
    if user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Se requiere rol de administrador"
        )
    return user


async def get_current_wholesaler(
    user: dict = Depends(get_current_user),
) -> dict:
    """Requiere que el usuario tenga role = 'wholesaler' o 'admin'."""
    if user["role"] not in ("wholesaler", "admin"):
        raise HTTPException(
            status_code=403,
            detail="Se requiere rol de mayorista"
        )
    return user
