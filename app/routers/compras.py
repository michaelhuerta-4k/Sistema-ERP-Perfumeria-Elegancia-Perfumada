import io
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import pandas as pd

from app.database import get_db
from app.models import Compra, DetalleCompra, Producto, EstadoCompra
from app.schemas import CompraCreate, CompraResponse
from app.logic import aplicar_recepcion_compra, aplicar_anulacion_compra

router = APIRouter(prefix="/compras", tags=["Compras"])

@router.get("", response_model=List[CompraResponse])
def listar_compras(
    estado: Optional[str] = None,
    desde: Optional[str] = None,
    hasta: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Compra)
    if estado:
        query = query.filter(Compra.estado == estado)
    if desde:
        try:
            d_desde = datetime.fromisoformat(desde)
            query = query.filter(Compra.fecha >= d_desde)
        except ValueError:
            pass
    if hasta:
        try:
            d_hasta = datetime.fromisoformat(hasta)
            query = query.filter(Compra.fecha <= d_hasta)
        except ValueError:
            pass
            
    compras = query.order_by(Compra.fecha.desc()).all()
    # Calcular total_costo para cada compra
    for c in compras:
        c.total_costo = sum(d.cantidad * d.costo_unitario for d in c.detalles)
    return compras

@router.get("/exportar")
def exportar_compras_excel(
    desde: Optional[str] = None,
    hasta: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Compra)
    if desde:
        try:
            query = query.filter(Compra.fecha >= datetime.fromisoformat(desde))
        except ValueError:
            pass
    if hasta:
        try:
            query = query.filter(Compra.fecha <= datetime.fromisoformat(hasta))
        except ValueError:
            pass

    compras = query.order_by(Compra.fecha.desc()).all()
    filas = []
    for c in compras:
        for d in c.detalles:
            filas.append({
                "ID Compra": c.id,
                "Fecha": c.fecha.strftime("%Y-%m-%d %H:%M"),
                "Proveedor": c.proveedor,
                "Estado": c.estado,
                "SKU Producto": d.producto.sku if d.producto else "",
                "Producto": d.producto.nombre if d.producto else "",
                "Cantidad": d.cantidad,
                "Costo Unitario": d.costo_unitario,
                "Subtotal": d.cantidad * d.costo_unitario
            })

    df = pd.DataFrame(filas) if filas else pd.DataFrame(columns=[
        "ID Compra", "Fecha", "Proveedor", "Estado", "SKU Producto", "Producto", "Cantidad", "Costo Unitario", "Subtotal"
    ])

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Compras")
    output.seek(0)

    headers = {"Content-Disposition": "attachment; filename=reporte_compras.xlsx"}
    return StreamingResponse(
        output,
        headers=headers,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

@router.get("/{compra_id}", response_model=CompraResponse)
def obtener_compra(compra_id: int, db: Session = Depends(get_db)):
    compra = db.query(Compra).filter(Compra.id == compra_id).first()
    if not compra:
        raise HTTPException(status_code=404, detail="Compra no encontrada")
    compra.total_costo = sum(d.cantidad * d.costo_unitario for d in compra.detalles)
    return compra

@router.post("", response_model=CompraResponse, status_code=201)
def crear_compra(datos: CompraCreate, db: Session = Depends(get_db)):
    if not datos.detalles:
        raise HTTPException(status_code=400, detail="La compra debe contener al menos un ítem.")
    
    compra = Compra(
        proveedor=datos.proveedor.strip(),
        fecha=datos.fecha or datetime.utcnow(),
        estado=EstadoCompra.PENDIENTE.value
    )
    db.add(compra)
    db.flush()

    for item in datos.detalles:
        if item.cantidad <= 0 or item.costo_unitario < 0:
            raise HTTPException(status_code=400, detail="Cantidad y costo unitario deben ser positivos.")
        
        prod = db.query(Producto).filter(Producto.id == item.producto_id).first()
        if not prod:
            raise HTTPException(status_code=404, detail=f"Producto ID {item.producto_id} no existe.")

        db.add(DetalleCompra(
            compra_id=compra.id,
            producto_id=item.producto_id,
            cantidad=item.cantidad,
            costo_unitario=item.costo_unitario
        ))

    db.commit()
    db.refresh(compra)
    compra.total_costo = sum(d.cantidad * d.costo_unitario for d in compra.detalles)
    return compra

@router.put("/{compra_id}/recibir", response_model=CompraResponse)
def recibir_compra(compra_id: int, db: Session = Depends(get_db)):
    """
    Cambia estado a 'Recibida', suma las cantidades al inventario y genera MovimientoInventario Entrada.
    """
    compra = db.query(Compra).filter(Compra.id == compra_id).first()
    if not compra:
        raise HTTPException(status_code=404, detail="Compra no encontrada")
    
    aplicar_recepcion_compra(compra, db)
    compra.total_costo = sum(d.cantidad * d.costo_unitario for d in compra.detalles)
    return compra

@router.put("/{compra_id}/anular", response_model=CompraResponse)
def anular_compra(compra_id: int, db: Session = Depends(get_db)):
    """
    Anula la compra. Si estaba Recibida, descuenta el stock que se había sumado.
    """
    compra = db.query(Compra).filter(Compra.id == compra_id).first()
    if not compra:
        raise HTTPException(status_code=404, detail="Compra no encontrada")
    
    aplicar_anulacion_compra(compra, db)
    compra.total_costo = sum(d.cantidad * d.costo_unitario for d in compra.detalles)
    return compra

@router.delete("/{compra_id}")
def eliminar_compra(compra_id: int, db: Session = Depends(get_db)):
    """
    Eliminación real únicamente para compras en estado Pendiente (sin movimientos de stock).
    """
    compra = db.query(Compra).filter(Compra.id == compra_id).first()
    if not compra:
        raise HTTPException(status_code=404, detail="Compra no encontrada")

    if compra.estado != EstadoCompra.PENDIENTE.value:
        raise HTTPException(
            status_code=400,
            detail=f"Solo se pueden eliminar compras en estado Pendiente (estado actual: {compra.estado}). Para compras recibidas utilice Anular."
        )

    db.delete(compra)
    db.commit()
    return {"message": f"Compra #{compra_id} eliminada exitosamente"}
