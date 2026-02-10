#!/usr/bin/env python3
"""
Script para limpiar carritos anónimos viejos.

Este script elimina los cart_items que:
- No tienen user_id (son anónimos)
- Fueron creados hace más de X días

Uso:
    python cleanup_carts.py [--days 30] [--dry-run]

Argumentos:
    --days N     Eliminar items más viejos que N días (default: 30)
    --dry-run    Mostrar qué se eliminaría sin eliminar realmente

Cron job sugerido (ejecutar diariamente a las 3am):
    0 3 * * * cd /path/to/gepe-web-backend && python cleanup_carts.py >> /var/log/cleanup_carts.log 2>&1
"""

import argparse
import sys
from datetime import datetime, timedelta

# Agregar el directorio src al path
sys.path.insert(0, '.')

from src.database import SessionLocal
from src.models.cart import CartItem


def cleanup_old_carts(days: int = 30, dry_run: bool = False) -> int:
    """
    Elimina carritos anónimos más viejos que `days` días.
    
    Args:
        days: Número de días de antigüedad mínima para eliminar
        dry_run: Si es True, solo muestra qué se eliminaría
        
    Returns:
        Número de items eliminados (o que se eliminarían en dry_run)
    """
    db = SessionLocal()
    
    try:
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        # Buscar items anónimos viejos
        query = db.query(CartItem).filter(
            CartItem.user_id == None,  # Solo anónimos
            CartItem.created_at < cutoff  # Más viejos que cutoff
        )
        
        count = query.count()
        
        if dry_run:
            print(f"[DRY RUN] Se eliminarían {count} items de carritos anónimos más viejos que {days} días")
            
            # Mostrar algunos ejemplos
            examples = query.limit(5).all()
            if examples:
                print("\nEjemplos de items a eliminar:")
                for item in examples:
                    created = item.created_at.strftime('%Y-%m-%d %H:%M') if item.created_at else 'N/A'
                    print(f"  - ID {item.id}: producto={item.product_id}, session={item.session_id[:8] if item.session_id else 'N/A'}..., creado={created}")
        else:
            deleted = query.delete()
            db.commit()
            print(f"Eliminados {deleted} items de carritos anónimos más viejos que {days} días")
            return deleted
        
        return count
        
    except Exception as e:
        db.rollback()
        print(f"Error durante la limpieza: {e}")
        raise
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(
        description='Limpia carritos anónimos viejos de la base de datos'
    )
    parser.add_argument(
        '--days',
        type=int,
        default=30,
        help='Eliminar items más viejos que N días (default: 30)'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Mostrar qué se eliminaría sin eliminar realmente'
    )
    
    args = parser.parse_args()
    
    print(f"{'='*50}")
    print(f"Limpieza de carritos anónimos - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*50}")
    print(f"Parámetros: días={args.days}, dry_run={args.dry_run}")
    print()
    
    count = cleanup_old_carts(days=args.days, dry_run=args.dry_run)
    
    print()
    print(f"{'='*50}")
    print(f"Completado. {'[DRY RUN] ' if args.dry_run else ''}Items procesados: {count}")
    print(f"{'='*50}")


if __name__ == "__main__":
    main()
