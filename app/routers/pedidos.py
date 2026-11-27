import io
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse, Response
from sqlalchemy.orm import Session
import pandas as pd

from app.database import get_db
from app.models import (
    Pedido, DetallePedido, Producto, Pack,
    EstadoPedido, CanalPedido, MetodoPago
)
from app.schemas import (
    PedidoCreate, PedidoResponse, PedidoUpdateEstado, PedidoUpdateInfo, PedidoUpdate
)
from app.logic import (
    precio_para_cantidad, aplicar_confirmacion_pedido, aplicar_cancelacion_pedido
)
from app.routers.configuracion import obtener_o_crear_config
from app.pdf import generar_pdf_guia_pedido, generar_pdf_guia_general

router = APIRouter(prefix="/pedidos", tags=["Pedidos"])

@router.get("", response_model=List[PedidoResponse])
def listar_pedidos(
    estado: Optional[str] = None,
    canal: Optional[str] = None,
    desde: Optional[str] = None,
    hasta: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Pedido)
    if estado:
        query = query.filter(Pedido.estado == estado)
    if canal:
        query = query.filter(Pedido.canal == canal)
    if desde:
        try:
            query = query.filter(Pedido.fecha >= datetime.fromisoformat(desde))
        except ValueError:
            pass
    if hasta:
        try:
            query = query.filter(Pedido.fecha <= datetime.fromisoformat(hasta))
        except ValueError:
            pass
    return query.order_by(Pedido.fecha.desc()).all()

@router.get("/exportar")
def exportar_pedidos_excel(
    desde: Optional[str] = None,
    hasta: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Pedido)
    if desde:
        try:
            query = query.filter(Pedido.fecha >= datetime.fromisoformat(desde))
        except ValueError:
            pass
    if hasta:
        try:
            query = query.filter(Pedido.fecha <= datetime.fromisoformat(hasta))
        except ValueError:
            pass

    pedidos = query.order_by(Pedido.fecha.desc()).all()
    filas = []
    for p in pedidos:
        for d in p.detalles:
            item_nombre = ""
            if d.producto:
                item_nombre = f"[{d.producto.sku}] {d.producto.nombre}"
            elif d.pack:
                item_nombre = f"[PACK] {d.pack.nombre}"
            else:
                item_nombre = d.descripcion_libre or ""

            filas.append({
                "ID Pedido": p.id,
                "Fecha": p.fecha.strftime("%Y-%m-%d %H:%M"),
                "Cliente": p.cliente_nombre,
                "Contacto": p.cliente_contacto or "",
                "Canal": p.canal,
                "Dirección Envío": p.direccion_envio or "",
                "Estado": p.estado,
                "Método Pago": p.metodo_pago,
                "Pago Completo": "SÍ" if p.pago_completo else "NO",
                "Total Pedido": p.total,
                "Ítem": item_nombre,
                "Cantidad": d.cantidad,
                "Precio Unitario": d.precio_unitario,
                "Subtotal Línea": d.subtotal
            })

    df = pd.DataFrame(filas) if filas else pd.DataFrame(columns=[
        "ID Pedido", "Fecha", "Cliente", "Contacto", "Canal", "Dirección Envío", "Estado",
        "Método Pago", "Pago Completo", "Total Pedido", "Ítem", "Cantidad",
        "Precio Unitario", "Subtotal Línea"
    ])

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Pedidos")
    output.seek(0)

    headers = {"Content-Disposition": "attachment; filename=reporte_pedidos.xlsx"}
    return StreamingResponse(
        output,
        headers=headers,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

@router.get("/guia-general")
def descargar_guia_general(
    fecha: Optional[str] = None,
    db: Session = Depends(get_db)
):
    if not fecha:
        fecha_obj = datetime.utcnow().date()
        fecha_str = fecha_obj.isoformat()
    else:
        try:
            fecha_obj = datetime.fromisoformat(fecha).date()
            fecha_str = fecha_obj.isoformat()
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de fecha inválido. Use YYYY-MM-DD.")

    inicio_dia = datetime.combine(fecha_obj, datetime.min.time())
    fin_dia = datetime.combine(fecha_obj, datetime.max.time())

    estados_guia = [EstadoPedido.CONFIRMADO.value, EstadoPedido.ENVIADO.value]
    pedidos = db.query(Pedido).filter(
        Pedido.estado.in_(estados_guia),
        Pedido.fecha >= inicio_dia,
        Pedido.fecha <= fin_dia
    ).order_by(Pedido.canal.asc(), Pedido.id.asc()).all()

    cfg = obtener_o_crear_config(db)
    pdf_bytes = generar_pdf_guia_general(pedidos, fecha_str, cfg)
    filename = f"guia_general_despachos_{fecha_str}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'}
    )

@router.get("/{pedido_id}/guia")
def descargar_guia_individual(pedido_id: int, db: Session = Depends(get_db)):
    pedido = db.query(Pedido).filter(Pedido.id == pedido_id).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    estados_permitidos = [EstadoPedido.CONFIRMADO.value, EstadoPedido.ENVIADO.value, EstadoPedido.ENTREGADO.value]
    if pedido.estado not in estados_permitidos:
        raise HTTPException(
            status_code=400,
            detail=f"La guía solo está disponible para pedidos en estado Confirmado, Enviado o Entregado (actual: {pedido.estado})."
        )

    cfg = obtener_o_crear_config(db)
    pdf_bytes = generar_pdf_guia_pedido(pedido, cfg)
    filename = f"guia_despacho_pedido_{pedido.id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'}
    )

@router.get("/{pedido_id}", response_model=PedidoResponse)
def obtener_pedido(pedido_id: int, db: Session = Depends(get_db)):
    pedido = db.query(Pedido).filter(Pedido.id == pedido_id).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    return pedido

@router.post("", response_model=PedidoResponse, status_code=201)
def crear_pedido(datos: PedidoCreate, db: Session = Depends(get_db)):
    if not datos.detalles:
        raise HTTPException(status_code=400, detail="El pedido debe incluir al menos una línea.")

    pedido = Pedido(
        cotizacion_origen_id=datos.cotizacion_origen_id,
        cliente_nombre=datos.cliente_nombre.strip(),
        cliente_contacto=datos.cliente_contacto.strip() if datos.cliente_contacto else None,
        canal=datos.canal,
        direccion_envio=datos.direccion_envio.strip() if datos.direccion_envio else None,
        estado=EstadoPedido.PENDIENTE.value,
        metodo_pago=datos.metodo_pago,
        pago_completo=datos.pago_completo,
        fecha=datetime.utcnow(),
        total=0.0
    )
    db.add(pedido)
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
                precio_unitario = float(item.precio_unitario)
            else:
                p_auto, _ = precio_para_cantidad(prod, item.cantidad)
                if p_auto is None:
                    raise HTTPException(
                        status_code=400,
                        detail=f"El producto '{prod.nombre}' requiere precio unitario manual (es consultar)."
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
                raise HTTPException(status_code=400, detail="Líneas libres requieren precio unitario.")
            precio_unitario = float(item.precio_unitario)
        else:
            raise HTTPException(status_code=400, detail="Línea inválida.")

        subtotal = round(precio_unitario * item.cantidad, 2)
        total_acumulado += subtotal

        det = DetallePedido(
            pedido_id=pedido.id,
            producto_id=item.producto_id,
            pack_id=item.pack_id,
            descripcion_libre=descripcion,
            cantidad=item.cantidad,
            precio_unitario=precio_unitario,
            subtotal=subtotal
        )
        db.add(det)

    cfg = obtener_o_crear_config(db)
    pedido.subtotal = round(total_acumulado, 2)
    if cfg.igv_activo:
        pedido.igv = round(pedido.subtotal * (float(cfg.igv_porcentaje) / 100.0), 2)
        pedido.total = round(pedido.subtotal + pedido.igv, 2)
    else:
        pedido.igv = 0.0
        pedido.total = pedido.subtotal

    db.commit()
    db.refresh(pedido)
    return pedido

@router.put("/{pedido_id}/estado", response_model=PedidoResponse)
def cambiar_estado_pedido(
    pedido_id: int,
    datos: PedidoUpdateEstado,
    db: Session = Depends(get_db)
):
    """
    Transición de estados:
    - Pendiente -> Confirmado: descuenta stock (expandiendo packs) y crea MovimientoInventario Salida.
    - Confirmado/Enviado/Entregado -> Cancelado: revierte stock y crea MovimientoInventario Entrada.
    - Confirmado -> Enviado -> Entregado: transiciones logísticas normales.
    """
    pedido = db.query(Pedido).filter(Pedido.id == pedido_id).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    nuevo_estado = datos.estado
    estado_actual = pedido.estado

    if nuevo_estado == estado_actual:
        return pedido

    if nuevo_estado == EstadoPedido.CONFIRMADO.value:
        if estado_actual != EstadoPedido.PENDIENTE.value:
            raise HTTPException(status_code=400, detail=f"No se puede confirmar un pedido en estado '{estado_actual}'.")
        aplicar_confirmacion_pedido(pedido, db)

    elif nuevo_estado == EstadoPedido.CANCELADO.value:
        aplicar_cancelacion_pedido(pedido, db)

    elif nuevo_estado in [EstadoPedido.ENVIADO.value, EstadoPedido.ENTREGADO.value]:
        # Para enviar o entregar, debe estar confirmado previamente
        if estado_actual not in [EstadoPedido.CONFIRMADO.value, EstadoPedido.ENVIADO.value]:
            raise HTTPException(
                status_code=400,
                detail=f"Debe confirmar el pedido antes de marcarlo como '{nuevo_estado}'."
            )
        pedido.estado = nuevo_estado
        db.commit()

    elif nuevo_estado == EstadoPedido.PENDIENTE.value:
        raise HTTPException(
            status_code=400,
            detail="No se puede regresar un pedido confirmado a estado 'Pendiente'."
        )
    else:
        raise HTTPException(status_code=400, detail=f"Estado desconocido: {nuevo_estado}")

    db.refresh(pedido)
    return pedido

@router.put("/{pedido_id}/info", response_model=PedidoResponse)
def actualizar_info_pedido(
    pedido_id: int,
    datos: PedidoUpdateInfo,
    db: Session = Depends(get_db)
):
    pedido = db.query(Pedido).filter(Pedido.id == pedido_id).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    if datos.canal is not None:
        pedido.canal = datos.canal
    if datos.direccion_envio is not None:
        pedido.direccion_envio = datos.direccion_envio.strip() if datos.direccion_envio else None
    if datos.metodo_pago is not None:
        pedido.metodo_pago = datos.metodo_pago
    if datos.pago_completo is not None:
        pedido.pago_completo = datos.pago_completo

    db.commit()
    db.refresh(pedido)
    return pedido

@router.put("/{pedido_id}", response_model=PedidoResponse)
def actualizar_pedido(
    pedido_id: int,
    datos: PedidoUpdate,
    db: Session = Depends(get_db)
):
    """
    Actualiza un pedido existente en estado Pendiente.
    Permite modificar cliente, contacto, canal, dirección de envío, método de pago, pago_completo y sus líneas
    sin duplicar pedidos ni líneas.
    """
    pedido = db.query(Pedido).filter(Pedido.id == pedido_id).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    if pedido.estado != EstadoPedido.PENDIENTE.value:
        raise HTTPException(
            status_code=400,
            detail=f"Solo se pueden editar pedidos en estado Pendiente (estado actual: {pedido.estado})."
        )

    if datos.cliente_nombre is not None:
        cliente_clean = datos.cliente_nombre.strip()
        if not cliente_clean:
            raise HTTPException(status_code=400, detail="El nombre del cliente no puede estar vacío.")
        pedido.cliente_nombre = cliente_clean

    if datos.cliente_contacto is not None:
        pedido.cliente_contacto = datos.cliente_contacto.strip() if datos.cliente_contacto else None

    if datos.canal is not None:
        pedido.canal = datos.canal

    if datos.direccion_envio is not None:
        pedido.direccion_envio = datos.direccion_envio.strip() if datos.direccion_envio else None

    if datos.metodo_pago is not None:
        pedido.metodo_pago = datos.metodo_pago

    if datos.pago_completo is not None:
        pedido.pago_completo = datos.pago_completo

    # Si se envían detalles, reemplazarlos sin duplicar líneas
    if datos.detalles is not None:
        if not datos.detalles:
            raise HTTPException(status_code=400, detail="El pedido debe incluir al menos una línea.")

        db.query(DetallePedido).filter(DetallePedido.pedido_id == pedido.id).delete()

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
                    precio_unitario = float(item.precio_unitario)
                else:
                    p_auto, _ = precio_para_cantidad(prod, item.cantidad)
                    if p_auto is None:
                        raise HTTPException(
                            status_code=400,
                            detail=f"El producto '{prod.nombre}' requiere precio unitario manual (es consultar)."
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
                    raise HTTPException(status_code=400, detail="Líneas libres requieren precio unitario.")
                precio_unitario = float(item.precio_unitario)
            else:
                raise HTTPException(status_code=400, detail="Línea inválida.")

            subtotal = round(precio_unitario * item.cantidad, 2)
            total_acumulado += subtotal

            det = DetallePedido(
                pedido_id=pedido.id,
                producto_id=item.producto_id,
                pack_id=item.pack_id,
                descripcion_libre=descripcion,
                cantidad=item.cantidad,
                precio_unitario=precio_unitario,
                subtotal=subtotal
            )
            db.add(det)

        cfg = obtener_o_crear_config(db)
        pedido.subtotal = round(total_acumulado, 2)
        if cfg.igv_activo:
            pedido.igv = round(pedido.subtotal * (float(cfg.igv_porcentaje) / 100.0), 2)
            pedido.total = round(pedido.subtotal + pedido.igv, 2)
        else:
            pedido.igv = 0.0
            pedido.total = pedido.subtotal

    db.commit()
    db.refresh(pedido)
    return pedido

@router.delete("/{pedido_id}")
def eliminar_pedido(pedido_id: int, db: Session = Depends(get_db)):
    """
    Eliminación real únicamente para pedidos en estado Pendiente (sin movimientos de stock).
    """
    pedido = db.query(Pedido).filter(Pedido.id == pedido_id).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    if pedido.estado != EstadoPedido.PENDIENTE.value:
        raise HTTPException(
            status_code=400,
            detail=f"Solo se pueden eliminar pedidos en estado Pendiente (estado actual: {pedido.estado}). Para otros estados utilice Cancelar."
        )

    db.delete(pedido)
    db.commit()
    return {"message": f"Pedido #{pedido_id} eliminado exitosamente"}
