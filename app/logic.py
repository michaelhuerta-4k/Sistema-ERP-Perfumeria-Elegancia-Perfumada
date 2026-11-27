from typing import Optional, Tuple, Dict
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.models import (
    Producto, Pack, MovimientoInventario, TipoMovimiento,
    Compra, EstadoCompra, Pedido, EstadoPedido, Cotizacion, EstadoCotizacion
)

def precio_para_cantidad(producto: Producto, cantidad: int) -> Tuple[Optional[float], str]:
    """
    Regla clave del negocio:
    - si es_consultar == true -> no hay precio automático, se ingresa manual en cotización/pedido
    - cantidad < 6 -> precio_b2c
    - 6 <= cantidad < 12 -> precio_b2b_6
    - cantidad >= 12 -> precio_b2b_12
    Devuelve (precio_unitario, descripcion_tramo)
    """
    if producto.es_consultar:
        return None, "Consultar (Precio manual)"
    
    if cantidad < 6:
        return float(producto.precio_b2c), "B2C (1-5 unidades)"
    elif 6 <= cantidad < 12:
        return float(producto.precio_b2b_6), "B2B Tramo 1 (6-11 unidades)"
    else:
        return float(producto.precio_b2b_12), "B2B Tramo 2 (12+ unidades)"

def aplicar_recepcion_compra(compra: Compra, db: Session):
    """
    Suma stock al recibir una compra y registra MovimientoInventario tipo Entrada.
    """
    if compra.estado == EstadoCompra.RECIBIDA.value:
        raise HTTPException(status_code=400, detail="La compra ya fue recibida anteriormente.")
    
    for det in compra.detalles:
        producto = db.query(Producto).filter(Producto.id == det.producto_id).first()
        if not producto:
            continue
        producto.stock_actual += det.cantidad
        mov = MovimientoInventario(
            producto_id=producto.id,
            tipo=TipoMovimiento.ENTRADA.value,
            cantidad=det.cantidad,
            motivo=f"Recepción de compra #{compra.id} (Proveedor: {compra.proveedor})",
            referencia_tipo="Compra",
            referencia_id=compra.id
        )
        db.add(mov)
    
    compra.estado = EstadoCompra.RECIBIDA.value
    db.commit()

def aplicar_anulacion_compra(compra: Compra, db: Session):
    """
    Si una compra ya recibida es anulada, descuenta el stock que se había sumado.
    """
    if compra.estado == EstadoCompra.ANULADA.value:
        raise HTTPException(status_code=400, detail="La compra ya se encuentra anulada.")
    
    was_recibida = (compra.estado == EstadoCompra.RECIBIDA.value)
    
    if was_recibida:
        for det in compra.detalles:
            producto = db.query(Producto).filter(Producto.id == det.producto_id).first()
            if not producto:
                continue
            producto.stock_actual -= det.cantidad
            mov = MovimientoInventario(
                producto_id=producto.id,
                tipo=TipoMovimiento.SALIDA.value,
                cantidad=det.cantidad,
                motivo=f"Reversión por anulación de compra #{compra.id}",
                referencia_tipo="Compra",
                referencia_id=compra.id
            )
            db.add(mov)
            
    compra.estado = EstadoCompra.ANULADA.value
    db.commit()

def calcular_requerimientos_stock_pedido(pedido: Pedido, db: Session) -> Dict[int, int]:
    """
    Calcula la cantidad total de cada producto necesaria para el pedido,
    expandiendo los packs/combos en sus productos componentes.
    """
    requeridos: Dict[int, int] = {}
    
    for det in pedido.detalles:
        if det.producto_id:
            requeridos[det.producto_id] = requeridos.get(det.producto_id, 0) + det.cantidad
        elif det.pack_id:
            pack = db.query(Pack).filter(Pack.id == det.pack_id).first()
            if pack:
                for item in pack.items:
                    cant_total = det.cantidad * item.cantidad
                    requeridos[item.producto_id] = requeridos.get(item.producto_id, 0) + cant_total
    return requeridos

def aplicar_confirmacion_pedido(pedido: Pedido, db: Session):
    """
    Resta stock al confirmar un pedido (expandiendo packs) y registra MovimientoInventario tipo Salida.
    Si no hay stock suficiente, bloquea y avisa.
    """
    if pedido.estado in [EstadoPedido.CONFIRMADO.value, EstadoPedido.ENVIADO.value, EstadoPedido.ENTREGADO.value]:
        raise HTTPException(status_code=400, detail="El pedido ya está confirmado o en proceso posterior.")
    
    if pedido.estado == EstadoPedido.CANCELADO.value:
        raise HTTPException(status_code=400, detail="No se puede confirmar un pedido cancelado directamente.")

    requeridos = calcular_requerimientos_stock_pedido(pedido, db)
    
    # 1. Validar disponibilidad de stock
    insuficientes = []
    productos_map = {}
    for prod_id, cant_necesaria in requeridos.items():
        producto = db.query(Producto).filter(Producto.id == prod_id).first()
        if not producto:
            insuficientes.append(f"Producto ID {prod_id} no existe")
            continue
        productos_map[prod_id] = producto
        if producto.stock_actual < cant_necesaria:
            insuficientes.append(
                f"'{producto.nombre}' (SKU: {producto.sku}) — Stock actual: {producto.stock_actual}, Necesario: {cant_necesaria}"
            )
            
    if insuficientes:
        raise HTTPException(
            status_code=400,
            detail="Stock insuficiente para confirmar el pedido: " + " | ".join(insuficientes)
        )
        
    # 2. Descontar stock y registrar salidas
    for prod_id, cant_necesaria in requeridos.items():
        producto = productos_map[prod_id]
        producto.stock_actual -= cant_necesaria
        mov = MovimientoInventario(
            producto_id=producto.id,
            tipo=TipoMovimiento.SALIDA.value,
            cantidad=cant_necesaria,
            motivo=f"Despacho/Reserva Pedido #{pedido.id} ({pedido.cliente_nombre})",
            referencia_tipo="Pedido",
            referencia_id=pedido.id
        )
        db.add(mov)
        
    pedido.estado = EstadoPedido.CONFIRMADO.value
    db.commit()

def aplicar_cancelacion_pedido(pedido: Pedido, db: Session):
    """
    Si se cancela un pedido que ya había restado stock (Confirmado, Enviado, Entregado),
    se devuelven las unidades al inventario registrando MovimientoInventario tipo Entrada.
    """
    if pedido.estado == EstadoPedido.CANCELADO.value:
        raise HTTPException(status_code=400, detail="El pedido ya está cancelado.")
    
    was_deducted = pedido.estado in [
        EstadoPedido.CONFIRMADO.value,
        EstadoPedido.ENVIADO.value,
        EstadoPedido.ENTREGADO.value
    ]
    
    if was_deducted:
        requeridos = calcular_requerimientos_stock_pedido(pedido, db)
        for prod_id, cant in requeridos.items():
            producto = db.query(Producto).filter(Producto.id == prod_id).first()
            if producto:
                producto.stock_actual += cant
                mov = MovimientoInventario(
                    producto_id=producto.id,
                    tipo=TipoMovimiento.ENTRADA.value,
                    cantidad=cant,
                    motivo=f"Reversión por cancelación de Pedido #{pedido.id}",
                    referencia_tipo="Pedido",
                    referencia_id=pedido.id
                )
                db.add(mov)
                
    pedido.estado = EstadoPedido.CANCELADO.value
    db.commit()

def aplicar_ajuste_stock(producto_id: int, nuevo_stock: int, motivo: str, db: Session) -> MovimientoInventario:
    """
    Ajusta manualmente el stock de un producto y genera un registro de auditoría en MovimientoInventario.
    """
    producto = db.query(Producto).filter(Producto.id == producto_id).first()
    if not producto:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
        
    diferencia = nuevo_stock - producto.stock_actual
    producto.stock_actual = nuevo_stock
    
    mov = MovimientoInventario(
        producto_id=producto.id,
        tipo=TipoMovimiento.AJUSTE.value,
        cantidad=abs(diferencia),
        motivo=f"Ajuste manual: {motivo} (Delta: {diferencia:+d}, Nuevo Stock: {nuevo_stock})",
        referencia_tipo="Ajuste Manual",
        referencia_id=producto.id
    )
    db.add(mov)
    db.commit()
    db.refresh(mov)
    return mov
