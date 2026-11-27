from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Cotizacion, DetalleCotizacion, Pedido, DetallePedido,
    Producto, Pack, EstadoCotizacion, EstadoPedido
)
from app.schemas import (
    CotizacionCreate, CotizacionResponse, CotizacionUpdateEstado,
    PedidoResponse
)
from app.logic import precio_para_cantidad
from app.routers.configuracion import obtener_o_crear_config
from app.pdf import generar_pdf_cotizacion

router = APIRouter(prefix="/cotizaciones", tags=["Cotizaciones"])

@router.get("", response_model=List[CotizacionResponse])
def listar_cotizaciones(
    estado: Optional[str] = None,
    tipo_cliente: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Cotizacion)
    if estado:
        query = query.filter(Cotizacion.estado == estado)
    if tipo_cliente:
        query = query.filter(Cotizacion.tipo_cliente == tipo_cliente)
    return query.order_by(Cotizacion.fecha.desc()).all()

@router.get("/{cotizacion_id}", response_model=CotizacionResponse)
def obtener_cotizacion(cotizacion_id: int, db: Session = Depends(get_db)):
    cot = db.query(Cotizacion).filter(Cotizacion.id == cotizacion_id).first()
    if not cot:
        raise HTTPException(status_code=404, detail="Cotización no encontrada")
    return cot

@router.get("/{cotizacion_id}/pdf")
def descargar_pdf_cotizacion(cotizacion_id: int, db: Session = Depends(get_db)):
    cot = db.query(Cotizacion).filter(Cotizacion.id == cotizacion_id).first()
    if not cot:
        raise HTTPException(status_code=404, detail="Cotización no encontrada")
    cfg = obtener_o_crear_config(db)
    pdf_bytes = generar_pdf_cotizacion(cot, cfg)
    safe_name = "".join(c for c in cot.cliente_nombre if c.isalnum() or c in " _-").strip().replace(" ", "_")
    filename = f"cotizacion_{cot.id}_{safe_name}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'}
    )

@router.post("", response_model=CotizacionResponse, status_code=201)
def crear_cotizacion(datos: CotizacionCreate, db: Session = Depends(get_db)):
    if not datos.detalles:
        raise HTTPException(status_code=400, detail="La cotización debe incluir al menos una línea.")

    cot = Cotizacion(
        cliente_nombre=datos.cliente_nombre.strip(),
        cliente_contacto=datos.cliente_contacto.strip() if datos.cliente_contacto else None,
        tipo_cliente=datos.tipo_cliente,
        estado=EstadoCotizacion.PENDIENTE.value,
        fecha=datetime.utcnow(),
        total=0.0
    )
    db.add(cot)
    db.flush()

    total_acumulado = 0.0

    for item in datos.detalles:
        if item.cantidad <= 0:
            raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0.")

        precio_unitario = 0.0
        descripcion = item.descripcion_libre

        if item.producto_id:
            prod = db.query(Producto).filter(Producto.id == item.producto_id).first()
            if not prod:
                raise HTTPException(status_code=404, detail=f"Producto ID {item.producto_id} no existe.")

            if item.precio_unitario is not None and item.precio_unitario > 0:
                # Precio ingresado manualmente (típico para 'es_consultar' o descuento especial)
                precio_unitario = float(item.precio_unitario)
            else:
                p_auto, tramo_desc = precio_para_cantidad(prod, item.cantidad)
                if p_auto is None:
                    # Producto es_consultar y no envió precio
                    raise HTTPException(
                        status_code=400,
                        detail=f"El producto '{prod.nombre}' es de cotización manual (Consultar). Debe especificar un precio unitario."
                    )
                precio_unitario = p_auto

            if not descripcion:
                descripcion = f"{prod.nombre} (SKU: {prod.sku})"

        elif item.pack_id:
            pack = db.query(Pack).filter(Pack.id == item.pack_id).first()
            if not pack:
                raise HTTPException(status_code=404, detail=f"Pack ID {item.pack_id} no existe.")
            precio_unitario = float(item.precio_unitario) if item.precio_unitario is not None else float(pack.precio)
            if not descripcion:
                descripcion = f"Pack Combo: {pack.nombre}"

        elif item.descripcion_libre:
            if item.precio_unitario is None:
                raise HTTPException(status_code=400, detail="Líneas libres requieren precio unitario manual.")
            precio_unitario = float(item.precio_unitario)
        else:
            raise HTTPException(status_code=400, detail="Cada línea debe tener producto, pack o descripción.")

        subtotal = round(precio_unitario * item.cantidad, 2)
        total_acumulado += subtotal

        det = DetalleCotizacion(
            cotizacion_id=cot.id,
            producto_id=item.producto_id,
            pack_id=item.pack_id,
            descripcion_libre=descripcion,
            cantidad=item.cantidad,
            precio_unitario=precio_unitario,
            subtotal=subtotal
        )
        db.add(det)

    cfg = obtener_o_crear_config(db)
    cot.subtotal = round(total_acumulado, 2)
    if cfg.igv_activo:
        cot.igv = round(cot.subtotal * (float(cfg.igv_porcentaje) / 100.0), 2)
        cot.total = round(cot.subtotal + cot.igv, 2)
    else:
        cot.igv = 0.0
        cot.total = cot.subtotal

    db.commit()
    db.refresh(cot)
    return cot

@router.put("/{cotizacion_id}/estado", response_model=CotizacionResponse)
def actualizar_estado_cotizacion(
    cotizacion_id: int,
    datos: CotizacionUpdateEstado,
    db: Session = Depends(get_db)
):
    cot = db.query(Cotizacion).filter(Cotizacion.id == cotizacion_id).first()
    if not cot:
        raise HTTPException(status_code=404, detail="Cotización no encontrada")
    
    estados_validos = [e.value for e in EstadoCotizacion]
    if datos.estado not in estados_validos:
        raise HTTPException(status_code=400, detail=f"Estado inválido. Opciones: {estados_validos}")

    cot.estado = datos.estado
    db.commit()
    db.refresh(cot)
    return cot

@router.post("/{cotizacion_id}/convertir-a-pedido", response_model=PedidoResponse, status_code=201)
def convertir_cotizacion_a_pedido(cotizacion_id: int, db: Session = Depends(get_db)):
    """
    Regla de negocio:
    Cuando se aprueba una cotización, se puede convertir a Pedido.
    Se copian las líneas a un nuevo Pedido en estado 'Pendiente' y la cotización pasa a 'Convertida'.
    """
    cot = db.query(Cotizacion).filter(Cotizacion.id == cotizacion_id).first()
    if not cot:
        raise HTTPException(status_code=404, detail="Cotización no encontrada")

    if cot.estado not in [EstadoCotizacion.APROBADA.value, EstadoCotizacion.PENDIENTE.value]:
        raise HTTPException(
            status_code=400,
            detail=f"Solo cotizaciones 'Aprobada' o 'Pendiente' pueden convertirse a pedido (actual: {cot.estado})."
        )

    # Crear Pedido en Pendiente (no descuenta stock todavía, hasta pasar a Confirmado)
    nuevo_pedido = Pedido(
        cotizacion_origen_id=cot.id,
        cliente_nombre=cot.cliente_nombre,
        cliente_contacto=cot.cliente_contacto,
        canal="Por definir",
        estado=EstadoPedido.PENDIENTE.value,
        metodo_pago="Por definir",
        pago_completo=False,
        fecha=datetime.utcnow(),
        subtotal=cot.subtotal if cot.subtotal is not None else cot.total,
        igv=cot.igv if cot.igv is not None else 0.0,
        total=cot.total
    )
    db.add(nuevo_pedido)
    db.flush()

    for item in cot.detalles:
        det_ped = DetallePedido(
            pedido_id=nuevo_pedido.id,
            producto_id=item.producto_id,
            pack_id=item.pack_id,
            descripcion_libre=item.descripcion_libre,
            cantidad=item.cantidad,
            precio_unitario=item.precio_unitario,
            subtotal=item.subtotal
        )
        db.add(det_ped)

    # Actualizar estado de la cotización
    cot.estado = EstadoCotizacion.CONVERTIDA.value

    db.commit()
    db.refresh(nuevo_pedido)
    return nuevo_pedido

@router.delete("/{cotizacion_id}")
def eliminar_cotizacion(cotizacion_id: int, db: Session = Depends(get_db)):
    """
    Eliminación real únicamente para cotizaciones en estado Pendiente (sin movimientos de stock).
    """
    cot = db.query(Cotizacion).filter(Cotizacion.id == cotizacion_id).first()
    if not cot:
        raise HTTPException(status_code=404, detail="Cotización no encontrada")

    if cot.estado != EstadoCotizacion.PENDIENTE.value:
        raise HTTPException(
            status_code=400,
            detail=f"Solo se pueden eliminar cotizaciones en estado Pendiente (estado actual: {cot.estado})."
        )

    db.delete(cot)
    db.commit()
    return {"message": f"Cotización #{cotizacion_id} eliminada exitosamente"}
