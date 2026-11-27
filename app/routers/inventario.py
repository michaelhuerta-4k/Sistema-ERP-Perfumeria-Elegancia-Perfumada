from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import MovimientoInventario, Producto
from app.schemas import (
    MovimientoInventarioResponse, AjusteStockRequest
)
from app.logic import aplicar_ajuste_stock

router = APIRouter(prefix="/inventario", tags=["Inventario y Kardex"])

@router.get("/movimientos", response_model=List[MovimientoInventarioResponse])
def listar_movimientos(
    producto_id: Optional[int] = None,
    tipo: Optional[str] = None,
    desde: Optional[str] = None,
    hasta: Optional[str] = None,
    limite: int = 200,
    db: Session = Depends(get_db)
):
    query = db.query(MovimientoInventario)
    if producto_id:
        query = query.filter(MovimientoInventario.producto_id == producto_id)
    if tipo:
        query = query.filter(MovimientoInventario.tipo == tipo)
    if desde:
        try:
            query = query.filter(MovimientoInventario.fecha >= datetime.fromisoformat(desde))
        except ValueError:
            pass
    if hasta:
        try:
            query = query.filter(MovimientoInventario.fecha <= datetime.fromisoformat(hasta))
        except ValueError:
            pass

    return query.order_by(MovimientoInventario.fecha.desc()).limit(limite).all()

@router.post("/ajuste", response_model=MovimientoInventarioResponse)
def ajustar_stock_manual(datos: AjusteStockRequest, db: Session = Depends(get_db)):
    """
    Ajusta directamente el stock de un producto con justificación y trazabilidad.
    """
    if datos.nuevo_stock < 0:
        raise HTTPException(status_code=400, detail="El stock no puede ser negativo.")
    if not datos.motivo.strip():
        raise HTTPException(status_code=400, detail="Debe indicar el motivo del ajuste.")

    mov = aplicar_ajuste_stock(datos.producto_id, datos.nuevo_stock, datos.motivo.strip(), db)
    return mov
