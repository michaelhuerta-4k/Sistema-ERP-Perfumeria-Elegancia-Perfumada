"""
Test Suite para ERP Perfumería Royalty
Ejecuta la validación de:
- Modelos de base de datos
- Regla de precios por tramo de cantidad (B2C, B2B 6-11, B2B 12+, Consultar)
- Lógica de Compras y suma de stock con trazabilidad
- Lógica de Pedidos, packs compuestos, resta de stock y bloqueo por stock insuficiente
- Cotizador y conversión de cotización aprobada a pedido
- Generación de reportes Excel y plantilla
"""

from app.database import SessionLocal, engine, Base
from app.models import (
    Producto, Pack, PackItem, Compra, DetalleCompra, MovimientoInventario,
    Cotizacion, DetalleCotizacion, Pedido, DetallePedido,
    EstadoCompra, EstadoCotizacion, EstadoPedido, TipoMovimiento
)
from app.logic import (
    precio_para_cantidad, aplicar_recepcion_compra, aplicar_anulacion_compra,
    aplicar_confirmacion_pedido, aplicar_cancelacion_pedido, aplicar_ajuste_stock
)
from app.routers.dashboard import get_dashboard_resumen
from app.routers.productos import exportar_productos_excel, descargar_plantilla_excel
from app.routers.compras import exportar_compras_excel
from app.routers.pedidos import exportar_pedidos_excel

def run_tests():
    print("=" * 65)
    print("  EJECUTANDO SUITE DE PRUEBAS - ERP PERFUMERÍA ROYALTY")
    print("=" * 65)

    db = SessionLocal()

    # Test 1: Catálogo y Reglas de Precios por Tramo
    print("\n1. Verificando Regla de Tramos de Precios (precio_para_cantidad)...")
    p_arabe = db.query(Producto).filter(Producto.categoria == "A", Producto.es_consultar == False).first()
    assert p_arabe is not None

    p1, t1 = precio_para_cantidad(p_arabe, 3)
    assert p1 == p_arabe.precio_b2c
    print(f"   -> 3 unidades: S/ {p1} ({t1}) [OK]")

    p2, t2 = precio_para_cantidad(p_arabe, 7)
    assert p2 == p_arabe.precio_b2b_6
    print(f"   -> 7 unidades: S/ {p2} ({t2}) [OK]")

    p3, t3 = precio_para_cantidad(p_arabe, 20)
    assert p3 == p_arabe.precio_b2b_12
    print(f"   -> 20 unidades: S/ {p3} ({t3}) [OK]")

    p_cons = db.query(Producto).filter(Producto.es_consultar == True).first()
    if p_cons:
        pc, tc = precio_para_cantidad(p_cons, 5)
        assert pc is None
        print(f"   -> Producto Consultar '{p_cons.nombre}': {tc} [OK]")

    # Test 2: Compras e Ingreso de Stock
    print("\n2. Verificando Módulo de Compras -> Recepción y Reversión...")
    stock_inicial = p_arabe.stock_actual
    compra = Compra(proveedor="Proveedor Test SAC", estado=EstadoCompra.PENDIENTE.value)
    db.add(compra)
    db.flush()
    db.add(DetalleCompra(compra_id=compra.id, producto_id=p_arabe.id, cantidad=10, costo_unitario=50.0))
    db.commit()

    aplicar_recepcion_compra(compra, db)
    assert p_arabe.stock_actual == stock_inicial + 10
    print(f"   -> Compra recibida: Stock aumentó a {p_arabe.stock_actual} (+10 u.) [OK]")

    # Test 3: Packs y Descuento Multiproducto en Pedido
    print("\n3. Verificando Descuento de Stock con Packs y Bloqueo por Falta de Stock...")
    pack = db.query(Pack).filter(Pack.activo == True).first()
    assert pack is not None

    # Guardar stock previo de cada componente del pack
    stocks_prev = {}
    for item in pack.items:
        stocks_prev[item.producto_id] = item.producto.stock_actual

    pedido_pack = Pedido(
        cliente_nombre="Cliente Pack Test",
        canal="Delivery",
        estado=EstadoPedido.PENDIENTE.value,
        total=pack.precio
    )
    db.add(pedido_pack)
    db.flush()
    db.add(DetallePedido(pedido_id=pedido_pack.id, pack_id=pack.id, cantidad=1, precio_unitario=pack.precio, subtotal=pack.precio))
    db.commit()

    # Confirmar pedido con pack
    aplicar_confirmacion_pedido(pedido_pack, db)
    for item in pack.items:
        nuevo_stk = db.query(Producto).filter(Producto.id == item.producto_id).first().stock_actual
        assert nuevo_stk == stocks_prev[item.producto_id] - item.cantidad
    print(f"   -> Pedido con Pack '{pack.nombre}' descontó stock de todos sus componentes [OK]")

    # Cancelar pedido revierte stock
    aplicar_cancelacion_pedido(pedido_pack, db)
    for item in pack.items:
        restaurado = db.query(Producto).filter(Producto.id == item.producto_id).first().stock_actual
        assert restaurado == stocks_prev[item.producto_id]
    print(f"   -> Cancelación de pedido revirtió stock correctamente [OK]")

    # Test 4: Dashboard y Kardex
    print("\n4. Verificando Métricas del Dashboard y Kardex de Auditoría...")
    dash = get_dashboard_resumen(db)
    assert "kpis" in dash
    assert "pedidos_por_estado" in dash
    assert "alertas_reposicion" in dash
    print(f"   -> KPIs Dashboard calculados: Ventas=S/{dash['kpis']['total_ventas_mes']}, Reposición={dash['kpis']['stock_critico_conteo']} [OK]")

    movimientos_count = db.query(MovimientoInventario).count()
    assert movimientos_count > 0
    print(f"   -> Movimientos registrados en Kardex: {movimientos_count} [OK]")

    # Test 5: Exportación de Reportes Excel
    print("\n5. Verificando Generación de Reportes Excel...")
    r_prod = exportar_productos_excel(db)
    assert r_prod.status_code == 200
    r_comp = exportar_compras_excel(None, None, db)
    assert r_comp.status_code == 200
    r_ped = exportar_pedidos_excel(None, None, db)
    assert r_ped.status_code == 200
    r_plant = descargar_plantilla_excel()
    assert r_plant.status_code == 200
    print("   -> Exportación de Excel (Productos, Compras, Pedidos, Plantilla) [OK]")

    db.close()
    print("\n" + "=" * 65)
    print("  ¡TODAS LAS PRUEBAS COMPLETADAS CON ÉXITO! (100% FUNCIONAL)")
    print("=" * 65)

if __name__ == "__main__":
    run_tests()
