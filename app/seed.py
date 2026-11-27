from datetime import datetime, timedelta
from app.database import SessionLocal, Base, engine
from app.models import (
    Producto, Pack, PackItem, Compra, DetalleCompra, MovimientoInventario,
    Cotizacion, DetalleCotizacion, Pedido, DetallePedido, Configuracion,
    EstadoCompra, EstadoCotizacion, EstadoPedido, TipoMovimiento
)

def seed_database():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    # Si ya hay productos, no re-sembrar
    if db.query(Producto).count() > 0:
        db.close()
        return

    print("Inicializando datos de prueba para ERP Perfumería...")

    # 1. Configuración de la tienda
    config = Configuracion(
        nombre_negocio="Royalty Perfumes B2B & B2C",
        logo_url=None
    )
    db.add(config)

    # 2. Productos
    productos_iniciales = [
        # Árabes B2B (Categoría A)
        Producto(
            sku="LAT-ASAD-100",
            nombre="Lattafa Asad Eau De Parfum 100ml",
            marca="Lattafa",
            categoria="A",
            precio_b2c=135.0,
            precio_b2b_6=105.0,
            precio_b2b_12=92.0,
            es_consultar=False,
            stock_actual=34,
            stock_minimo=10,
            ubicacion="Estante A-01"
        ),
        Producto(
            sku="LAT-KHAM-100",
            nombre="Lattafa Khamrah EDP 100ml",
            marca="Lattafa",
            categoria="A",
            precio_b2c=160.0,
            precio_b2b_6=130.0,
            precio_b2b_12=115.0,
            es_consultar=False,
            stock_actual=18,
            stock_minimo=8,
            ubicacion="Estante A-02"
        ),
        Producto(
            sku="LAT-YARA-100",
            nombre="Lattafa Yara Rosa EDP 100ml",
            marca="Lattafa",
            categoria="A",
            precio_b2c=125.0,
            precio_b2b_6=98.0,
            precio_b2b_12=88.0,
            es_consultar=False,
            stock_actual=4,  # Stock bajo! (alerta de reposición)
            stock_minimo=12,
            ubicacion="Estante A-03"
        ),
        Producto(
            sku="AFN-9PM-100",
            nombre="Afnan 9 PM Pour Homme EDP 100ml",
            marca="Afnan",
            categoria="A",
            precio_b2c=155.0,
            precio_b2b_6=125.0,
            precio_b2b_12=110.0,
            es_consultar=False,
            stock_actual=22,
            stock_minimo=8,
            ubicacion="Estante A-04"
        ),
        Producto(
            sku="RAS-HAW-100",
            nombre="Rasasi Hawas for Him EDP 100ml",
            marca="Rasasi",
            categoria="A",
            precio_b2c=210.0,
            precio_b2b_6=180.0,
            precio_b2b_12=165.0,
            es_consultar=False,
            stock_actual=2,  # Stock bajo!
            stock_minimo=6,
            ubicacion="Estante A-05"
        ),
        Producto(
            sku="ARM-CDNI-105",
            nombre="Club De Nuit Intense Man EDT 105ml",
            marca="Armaf",
            categoria="A",
            precio_b2c=165.0,
            precio_b2b_6=135.0,
            precio_b2b_12=120.0,
            es_consultar=False,
            stock_actual=15,
            stock_minimo=6,
            ubicacion="Estante A-06"
        ),
        # Diseñador B2C (Categoría D)
        Producto(
            sku="DIO-SAUV-100",
            nombre="Dior Sauvage Eau De Parfum 100ml",
            marca="Christian Dior",
            categoria="D",
            precio_b2c=560.0,
            precio_b2b_6=510.0,
            precio_b2b_12=480.0,
            es_consultar=False,
            stock_actual=8,
            stock_minimo=4,
            ubicacion="Vitrina D-01"
        ),
        Producto(
            sku="CHA-BLEU-100",
            nombre="Bleu de Chanel EDP 100ml",
            marca="Chanel",
            categoria="D",
            precio_b2c=620.0,
            precio_b2b_6=570.0,
            precio_b2b_12=540.0,
            es_consultar=False,
            stock_actual=1,  # Stock crítico!
            stock_minimo=3,
            ubicacion="Vitrina D-02"
        ),
        Producto(
            sku="JPG-ELIX-125",
            nombre="Jean Paul Gaultier Le Male Elixir Parfum 125ml",
            marca="Jean Paul Gaultier",
            categoria="D",
            precio_b2c=540.0,
            precio_b2b_6=490.0,
            precio_b2b_12=460.0,
            es_consultar=False,
            stock_actual=6,
            stock_minimo=3,
            ubicacion="Vitrina D-03"
        ),
        Producto(
            sku="VER-EROS-100",
            nombre="Versace Eros Eau De Toilette 100ml",
            marca="Versace",
            categoria="D",
            precio_b2c=395.0,
            precio_b2b_6=350.0,
            precio_b2b_12=330.0,
            es_consultar=False,
            stock_actual=9,
            stock_minimo=4,
            ubicacion="Vitrina D-04"
        ),
        # Producto especial "Consultar" (alta rotación o edición limitada bajo pedido)
        Producto(
            sku="ROJ-ELYS-100",
            nombre="Roja Parfums Elysium Parfum Cologne 100ml",
            marca="Roja Dove",
            categoria="D",
            precio_b2c=0.0,
            precio_b2b_6=0.0,
            precio_b2b_12=0.0,
            es_consultar=True,
            stock_actual=1,
            stock_minimo=1,
            ubicacion="Caja Fuerte Nicho"
        ),
        # Sets y Body Sprays (Categoría S)
        Producto(
            sku="VS-PURE-250",
            nombre="Victoria's Secret Pure Seduction Body Mist 250ml",
            marca="Victoria's Secret",
            categoria="S",
            precio_b2c=65.0,
            precio_b2b_6=52.0,
            precio_b2b_12=44.0,
            es_consultar=False,
            stock_actual=45,
            stock_minimo=15,
            ubicacion="Estante S-01"
        ),
        Producto(
            sku="BBW-INST-236",
            nombre="Bath & Body Works In The Stars Fine Fragrance 236ml",
            marca="Bath & Body Works",
            categoria="S",
            precio_b2c=68.0,
            precio_b2b_6=54.0,
            precio_b2b_12=46.0,
            es_consultar=False,
            stock_actual=30,
            stock_minimo=10,
            ubicacion="Estante S-02"
        ),
    ]

    for p in productos_iniciales:
        db.add(p)
    db.commit()

    # Movimientos de inventario inicial para cada producto
    for p in productos_iniciales:
        if p.stock_actual > 0:
            db.add(MovimientoInventario(
                producto_id=p.id,
                tipo=TipoMovimiento.ENTRADA.value,
                cantidad=p.stock_actual,
                motivo="Inventario inicial apertura de tienda",
                fecha=datetime.utcnow() - timedelta(days=20),
                referencia_tipo="Ajuste Manual",
                referencia_id=p.id
            ))
    db.commit()

    # 3. Packs / Combos
    pack_arabe = Pack(
        nombre="Combo Árabe Estelar (Asad + Khamrah)",
        precio=275.0,
        activo=True
    )
    db.add(pack_arabe)
    db.flush()

    p_asad = db.query(Producto).filter(Producto.sku == "LAT-ASAD-100").first()
    p_kham = db.query(Producto).filter(Producto.sku == "LAT-KHAM-100").first()
    p_yara = db.query(Producto).filter(Producto.sku == "LAT-YARA-100").first()
    p_vs = db.query(Producto).filter(Producto.sku == "VS-PURE-250").first()

    db.add(PackItem(pack_id=pack_arabe.id, producto_id=p_asad.id, cantidad=1))
    db.add(PackItem(pack_id=pack_arabe.id, producto_id=p_kham.id, cantidad=1))

    pack_ladies = Pack(
        nombre="Dúo Sweet Pink (Yara Rosa + VS Pure Seduction)",
        precio=175.0,
        activo=True
    )
    db.add(pack_ladies)
    db.flush()
    db.add(PackItem(pack_id=pack_ladies.id, producto_id=p_yara.id, cantidad=1))
    db.add(PackItem(pack_id=pack_ladies.id, producto_id=p_vs.id, cantidad=1))
    db.commit()

    # 4. Compra registrada y recibida (para reflejar compras del mes)
    compra1 = Compra(
        proveedor="Distribuidora Perfumes del Golfo SAC",
        fecha=datetime.utcnow() - timedelta(days=12),
        estado=EstadoCompra.RECIBIDA.value
    )
    db.add(compra1)
    db.flush()

    db.add(DetalleCompra(
        compra_id=compra1.id,
        producto_id=p_asad.id,
        cantidad=20,
        costo_unitario=72.0
    ))
    db.add(DetalleCompra(
        compra_id=compra1.id,
        producto_id=p_kham.id,
        cantidad=15,
        costo_unitario=90.0
    ))
    db.commit()

    # 5. Cotizaciones de muestra
    cot1 = Cotizacion(
        cliente_nombre="Boutique Aromas del Sur EIRL",
        cliente_contacto="987654321 - aromasdelsur@gmail.com",
        tipo_cliente="B2B",
        estado=EstadoCotizacion.PENDIENTE.value,
        fecha=datetime.utcnow() - timedelta(hours=6),
        total=1320.0
    )
    db.add(cot1)
    db.flush()
    # 12 unidades de Asad (tramo 12+ = 92.0 c/u) + 2 de Sauvage
    p_sauv = db.query(Producto).filter(Producto.sku == "DIO-SAUV-100").first()
    db.add(DetalleCotizacion(
        cotizacion_id=cot1.id,
        producto_id=p_asad.id,
        descripcion_libre=f"{p_asad.nombre} (SKU: {p_asad.sku})",
        cantidad=12,
        precio_unitario=92.0,
        subtotal=1104.0
    ))
    db.add(DetalleCotizacion(
        cotizacion_id=cot1.id,
        producto_id=p_sauv.id,
        descripcion_libre=f"{p_sauv.nombre} (SKU: {p_sauv.sku})",
        cantidad=2,
        precio_unitario=560.0,
        subtotal=1120.0
    ))
    cot1.total = 1104.0 + 1120.0

    cot2 = Cotizacion(
        cliente_nombre="Carlos Mendoza",
        cliente_contacto="944112233",
        tipo_cliente="B2C",
        estado=EstadoCotizacion.APROBADA.value,
        fecha=datetime.utcnow() - timedelta(days=1),
        total=275.0
    )
    db.add(cot2)
    db.flush()
    db.add(DetalleCotizacion(
        cotizacion_id=cot2.id,
        pack_id=pack_arabe.id,
        descripcion_libre=f"Pack Combo: {pack_arabe.nombre}",
        cantidad=1,
        precio_unitario=275.0,
        subtotal=275.0
    ))
    db.commit()

    # 6. Pedidos de muestra
    # Pedido Confirmado
    ped1 = Pedido(
        cliente_nombre="Tienda Fragancias Chiclayo",
        cliente_contacto="978001122",
        canal="Marvisur",
        estado=EstadoPedido.CONFIRMADO.value,
        metodo_pago="BCP",
        pago_completo=True,
        fecha=datetime.utcnow() - timedelta(days=2),
        total=750.0
    )
    db.add(ped1)
    db.flush()
    db.add(DetallePedido(
        pedido_id=ped1.id,
        producto_id=p_asad.id,
        descripcion_libre=f"{p_asad.nombre} (SKU: {p_asad.sku})",
        cantidad=6,
        precio_unitario=105.0,  # Tramo 6-11
        subtotal=630.0
    ))
    db.add(DetallePedido(
        pedido_id=ped1.id,
        producto_id=p_vs.id,
        descripcion_libre=f"{p_vs.nombre} (SKU: {p_vs.sku})",
        cantidad=2,
        precio_unitario=65.0,
        subtotal=130.0
    ))
    ped1.total = 630.0 + 130.0

    # Registrar el movimiento de salida para ped1 (ya confirmado)
    db.add(MovimientoInventario(
        producto_id=p_asad.id,
        tipo=TipoMovimiento.SALIDA.value,
        cantidad=6,
        motivo=f"Despacho Pedido #{ped1.id} (Tienda Fragancias Chiclayo)",
        fecha=ped1.fecha,
        referencia_tipo="Pedido",
        referencia_id=ped1.id
    ))
    db.add(MovimientoInventario(
        producto_id=p_vs.id,
        tipo=TipoMovimiento.SALIDA.value,
        cantidad=2,
        motivo=f"Despacho Pedido #{ped1.id} (Tienda Fragancias Chiclayo)",
        fecha=ped1.fecha,
        referencia_tipo="Pedido",
        referencia_id=ped1.id
    ))

    # Pedido Pendiente
    ped2 = Pedido(
        cliente_nombre="Luciana Valdivia",
        cliente_contacto="955887766",
        canal="Delivery",
        estado=EstadoPedido.PENDIENTE.value,
        metodo_pago="Yape",
        pago_completo=False,
        fecha=datetime.utcnow() - timedelta(hours=3),
        total=175.0
    )
    db.add(ped2)
    db.flush()
    db.add(DetallePedido(
        pedido_id=ped2.id,
        pack_id=pack_ladies.id,
        descripcion_libre=f"Pack Combo: {pack_ladies.nombre}",
        cantidad=1,
        precio_unitario=175.0,
        subtotal=175.0
    ))

    db.commit()
    db.close()
    print("Base de datos inicializada exitosamente con catálogo y registros de prueba.")

if __name__ == "__main__":
    seed_database()
