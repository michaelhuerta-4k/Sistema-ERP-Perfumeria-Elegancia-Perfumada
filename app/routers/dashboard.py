from datetime import datetime, time, timedelta
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models import (
    Producto, Compra, EstadoCompra, Pedido, EstadoPedido,
    Cotizacion, EstadoCotizacion, DetallePedido, DetalleCompra, DetalleCotizacion
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

@router.get("/resumen")
def get_dashboard_resumen(
    db: Session = Depends(get_db),
    desde: Optional[str] = None,
    hasta: Optional[str] = None,
    categoria: Optional[str] = None,
    producto_id: Optional[int] = None
) -> Dict[str, Any]:
    ahora = datetime.utcnow()

    # Si se invoca directamente desde tests o python puro, sanitizar tipos:
    desde_str = desde if isinstance(desde, str) and desde.strip() else None
    hasta_str = hasta if isinstance(hasta, str) and hasta.strip() else None
    cat_str = categoria if isinstance(categoria, str) and categoria.strip() else None
    try:
        prod_id_int = int(producto_id) if producto_id is not None and not hasattr(producto_id, "default") else None
    except (ValueError, TypeError):
        prod_id_int = None

    # Rango de fechas por defecto: este mes si no se especifica
    if desde_str:
        try:
            inicio_dt = datetime.combine(datetime.fromisoformat(desde_str).date(), time.min)
        except ValueError:
            inicio_dt = datetime(ahora.year, ahora.month, 1, 0, 0, 0)
    else:
        inicio_dt = datetime(ahora.year, ahora.month, 1, 0, 0, 0)

    if hasta_str:
        try:
            fin_dt = datetime.combine(datetime.fromisoformat(hasta_str).date(), time.max)
        except ValueError:
            fin_dt = ahora
    else:
        fin_dt = ahora

    ventas_estados_validos = [
        EstadoPedido.CONFIRMADO.value,
        EstadoPedido.ENVIADO.value,
        EstadoPedido.ENTREGADO.value
    ]

    # 1. Alertas de reposición: stock_actual <= stock_minimo
    query_stock = db.query(Producto).filter(
        Producto.activo == True,
        Producto.stock_actual <= Producto.stock_minimo
    )
    if cat_str:
        query_stock = query_stock.filter(Producto.categoria == cat_str)
    if prod_id_int:
        query_stock = query_stock.filter(Producto.id == prod_id_int)

    prods_bajo_stock = query_stock.order_by(Producto.stock_actual.asc()).all()

    alertas_reposicion = [
        {
            "id": p.id,
            "sku": p.sku,
            "nombre": p.nombre,
            "marca": p.marca,
            "categoria": p.categoria,
            "stock_actual": p.stock_actual,
            "stock_minimo": p.stock_minimo,
            "deficiencia": max(0, p.stock_minimo - p.stock_actual),
            "imagen_url": p.imagen_url
        }
        for p in prods_bajo_stock
    ]

    # 2. Cotizaciones pendientes en el rango de fechas
    query_cot = db.query(Cotizacion).filter(
        Cotizacion.estado == EstadoCotizacion.PENDIENTE.value,
        Cotizacion.fecha >= inicio_dt,
        Cotizacion.fecha <= fin_dt
    )
    if prod_id_int:
        query_cot = query_cot.join(Cotizacion.detalles).filter(DetalleCotizacion.producto_id == prod_id_int)
    elif cat_str:
        query_cot = query_cot.join(Cotizacion.detalles).join(Producto, DetalleCotizacion.producto_id == Producto.id).filter(Producto.categoria == cat_str)

    cotizaciones_pendientes = query_cot.distinct().order_by(Cotizacion.fecha.desc()).all()

    lista_cot_pendientes = [
        {
            "id": c.id,
            "cliente_nombre": c.cliente_nombre,
            "cliente_contacto": c.cliente_contacto,
            "tipo_cliente": c.tipo_cliente,
            "total": c.total,
            "fecha": c.fecha.strftime("%Y-%m-%d %H:%M"),
            "items_conteo": len(c.detalles)
        }
        for c in cotizaciones_pendientes[:10]
    ]

    # 3. Pedidos por estado en el rango de fechas
    estados_posibles = [e.value for e in EstadoPedido]
    pedidos_por_estado = {e: 0 for e in estados_posibles}

    query_pedidos_base = db.query(Pedido).filter(
        Pedido.fecha >= inicio_dt,
        Pedido.fecha <= fin_dt
    )
    if prod_id_int:
        query_pedidos_base = query_pedidos_base.join(Pedido.detalles).filter(DetallePedido.producto_id == prod_id_int)
    elif cat_str:
        query_pedidos_base = query_pedidos_base.join(Pedido.detalles).join(Producto, DetallePedido.producto_id == Producto.id).filter(Producto.categoria == cat_str)

    counts_pedidos = (
        query_pedidos_base
        .with_entities(Pedido.estado, func.count(func.distinct(Pedido.id)))
        .group_by(Pedido.estado)
        .all()
    )
    for estado, cant in counts_pedidos:
        if estado in pedidos_por_estado:
            pedidos_por_estado[estado] = cant

    # 4. Compras en el rango de fechas (total gastado en compras Recibidas)
    query_compras = db.query(Compra).filter(
        Compra.estado == EstadoCompra.RECIBIDA.value,
        Compra.fecha >= inicio_dt,
        Compra.fecha <= fin_dt
    )
    compras_recibidas = query_compras.all()
    total_compras = 0.0
    for c in compras_recibidas:
        for d in c.detalles:
            if prod_id_int and d.producto_id != prod_id_int:
                continue
            if cat_str and d.producto and d.producto.categoria != cat_str:
                continue
            total_compras += d.cantidad * d.costo_unitario

    # 5. Ventas en el rango de fechas (total pedidos confirmados/enviados/entregados)
    query_ventas = db.query(Pedido).filter(
        Pedido.estado.in_(ventas_estados_validos),
        Pedido.fecha >= inicio_dt,
        Pedido.fecha <= fin_dt
    )
    pedidos_ventas = query_ventas.all()

    total_ventas = 0.0
    ventas_por_cat_dict = {"A": 0.0, "D": 0.0, "S": 0.0}
    ventas_por_fecha_dict = {}

    dias_diferencia = (fin_dt.date() - inicio_dt.date()).days
    agrupar_por_semana = dias_diferencia > 45

    for p in pedidos_ventas:
        fecha_p = p.fecha
        if agrupar_por_semana:
            # Agrupar por inicio de semana (lunes)
            lunes = fecha_p.date() - timedelta(days=fecha_p.weekday())
            clave_fecha = lunes.strftime("%Y-%m-%d")
        else:
            clave_fecha = fecha_p.strftime("%Y-%m-%d")

        monto_pedido_filtrado = 0.0

        for d in p.detalles:
            prod_item = d.producto
            if prod_id_int and d.producto_id != prod_id_int:
                continue
            if cat_str and prod_item and prod_item.categoria != cat_str:
                continue

            sub_linea = float(d.subtotal or 0.0)
            monto_pedido_filtrado += sub_linea

            # Acumular por categoría de producto
            cat_item = prod_item.categoria if prod_item else "A"
            if cat_item in ventas_por_cat_dict:
                ventas_por_cat_dict[cat_item] += sub_linea
            else:
                ventas_por_cat_dict[cat_item] = ventas_por_cat_dict.get(cat_item, 0.0) + sub_linea

        # Si no hubo filtros específicos de producto/categoría, tomamos el total del pedido con su IGV
        if not prod_id_int and not cat_str:
            monto_real_pedido = float(p.total)
            total_ventas += monto_real_pedido
            ventas_por_fecha_dict[clave_fecha] = ventas_por_fecha_dict.get(clave_fecha, 0.0) + monto_real_pedido
        else:
            total_ventas += monto_pedido_filtrado
            if monto_pedido_filtrado > 0:
                ventas_por_fecha_dict[clave_fecha] = ventas_por_fecha_dict.get(clave_fecha, 0.0) + monto_pedido_filtrado

    # Formatear evolución de ventas cronológicamente
    evolucion_ventas = []
    for k in sorted(ventas_por_fecha_dict.keys()):
        try:
            dt_k = datetime.fromisoformat(k)
            etiqueta = dt_k.strftime("Sem %W" if agrupar_por_semana else "%d %b")
        except Exception:
            etiqueta = k
        evolucion_ventas.append({
            "fecha": k,
            "etiqueta": etiqueta,
            "total": round(ventas_por_fecha_dict[k], 2)
        })

    # Si hay pocos puntos (ej. hoy o días vacíos en el rango), rellenar si es necesario
    if not evolucion_ventas and inicio_dt.date() == fin_dt.date():
        evolucion_ventas.append({
            "fecha": inicio_dt.strftime("%Y-%m-%d"),
            "etiqueta": inicio_dt.strftime("%d %b"),
            "total": round(total_ventas, 2)
        })

    # 6. Top 5 productos más vendidos en el rango filtrado
    query_top = (
        db.query(
            DetallePedido.producto_id,
            func.sum(DetallePedido.cantidad).label("total_unidades")
        )
        .join(Pedido, Pedido.id == DetallePedido.pedido_id)
        .filter(
            Pedido.estado.in_(ventas_estados_validos),
            Pedido.fecha >= inicio_dt,
            Pedido.fecha <= fin_dt,
            DetallePedido.producto_id != None
        )
    )
    if prod_id_int:
        query_top = query_top.filter(DetallePedido.producto_id == prod_id_int)
    if cat_str:
        query_top = query_top.join(Producto, DetallePedido.producto_id == Producto.id).filter(Producto.categoria == cat_str)

    top_vendidos_raw = (
        query_top.group_by(DetallePedido.producto_id)
        .order_by(func.sum(DetallePedido.cantidad).desc())
        .limit(5)
        .all()
    )

    top_productos = []
    for p_id, total_unidades in top_vendidos_raw:
        prod = db.query(Producto).filter(Producto.id == p_id).first()
        if prod:
            top_productos.append({
                "id": prod.id,
                "sku": prod.sku,
                "nombre": prod.nombre,
                "marca": prod.marca,
                "categoria": prod.categoria,
                "unidades_vendidas": int(total_unidades or 0),
                "imagen_url": prod.imagen_url
            })

    # Totales y conteos generales
    q_prods_activos = db.query(Producto).filter(Producto.activo == True)
    if cat_str:
        q_prods_activos = q_prods_activos.filter(Producto.categoria == cat_str)
    if prod_id_int:
        q_prods_activos = q_prods_activos.filter(Producto.id == prod_id_int)
    total_productos_activos = q_prods_activos.count()

    total_pedidos_periodo = sum(pedidos_por_estado.values())

    return {
        "filtros_aplicados": {
            "desde": inicio_dt.strftime("%Y-%m-%d"),
            "hasta": fin_dt.strftime("%Y-%m-%d"),
            "categoria": cat_str,
            "producto_id": prod_id_int
        },
        "kpis": {
            "total_ventas_mes": round(total_ventas, 2),
            "total_compras_mes": round(total_compras, 2),
            "ganancia_bruta_mes": round(total_ventas - total_compras, 2),
            "stock_critico_conteo": len(alertas_reposicion),
            "cotizaciones_pendientes_conteo": len(cotizaciones_pendientes),
            "total_productos_activos": total_productos_activos,
            "total_pedidos": total_pedidos_periodo
        },
        "pedidos_por_estado": pedidos_por_estado,
        "ventas_por_categoria": {
            k: round(v, 2) for k, v in ventas_por_cat_dict.items()
        },
        "evolucion_ventas": evolucion_ventas,
        "alertas_reposicion": alertas_reposicion,
        "cotizaciones_pendientes": lista_cot_pendientes,
        "top_productos": top_productos
    }
