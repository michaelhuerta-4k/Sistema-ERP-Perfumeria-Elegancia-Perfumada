import enum
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, Enum
)
from sqlalchemy.orm import relationship
from app.database import Base

class CategoriaProducto(str, enum.Enum):
    A = "A"  # Perfumería Árabe B2B
    D = "D"  # Perfumería Diseñador B2C
    S = "S"  # Sets y Body Sprays

class EstadoCompra(str, enum.Enum):
    PENDIENTE = "Pendiente"
    RECIBIDA = "Recibida"
    ANULADA = "Anulada"

class TipoMovimiento(str, enum.Enum):
    ENTRADA = "Entrada"
    SALIDA = "Salida"
    AJUSTE = "Ajuste"

class TipoCliente(str, enum.Enum):
    B2C = "B2C"
    B2B = "B2B"

class EstadoCotizacion(str, enum.Enum):
    PENDIENTE = "Pendiente"
    APROBADA = "Aprobada"
    RECHAZADA = "Rechazada"
    CONVERTIDA = "Convertida"

class CanalPedido(str, enum.Enum):
    SHALOM = "Shalom"
    MARVISUR = "Marvisur"
    RECOJO = "Recojo"
    DELIVERY = "Delivery"
    POR_DEFINIR = "Por definir"

class EstadoPedido(str, enum.Enum):
    PENDIENTE = "Pendiente"
    CONFIRMADO = "Confirmado"
    ENVIADO = "Enviado"
    ENTREGADO = "Entregado"
    CANCELADO = "Cancelado"

class MetodoPago(str, enum.Enum):
    YAPE = "Yape"
    PLIN = "Plin"
    BCP = "BCP"
    BBVA = "BBVA"
    POR_DEFINIR = "Por definir"

class Producto(Base):
    __tablename__ = "productos"

    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(50), unique=True, index=True, nullable=False)
    nombre = Column(String(200), nullable=False)
    marca = Column(String(100), nullable=False)
    categoria = Column(String(10), nullable=False, default="A")  # A, D, S
    precio_b2c = Column(Float, nullable=False, default=0.0)
    precio_b2b_6 = Column(Float, nullable=False, default=0.0)
    precio_b2b_12 = Column(Float, nullable=False, default=0.0)
    es_consultar = Column(Boolean, default=False)
    stock_actual = Column(Integer, default=0)
    stock_minimo = Column(Integer, default=5)
    ubicacion = Column(String(100), nullable=True)
    activo = Column(Boolean, default=True)
    imagen_url = Column(String(500), nullable=True)

    movimientos = relationship("MovimientoInventario", back_populates="producto")
    pack_items = relationship("PackItem", back_populates="producto")

class Pack(Base):
    __tablename__ = "packs"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(200), nullable=False)
    precio = Column(Float, nullable=False, default=0.0)
    activo = Column(Boolean, default=True)

    items = relationship("PackItem", back_populates="pack", cascade="all, delete-orphan")

class PackItem(Base):
    __tablename__ = "pack_items"

    id = Column(Integer, primary_key=True, index=True)
    pack_id = Column(Integer, ForeignKey("packs.id"), nullable=False)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=False)
    cantidad = Column(Integer, nullable=False, default=1)

    pack = relationship("Pack", back_populates="items")
    producto = relationship("Producto", back_populates="pack_items")

class Compra(Base):
    __tablename__ = "compras"

    id = Column(Integer, primary_key=True, index=True)
    proveedor = Column(String(200), nullable=False)
    fecha = Column(DateTime, default=datetime.utcnow)
    estado = Column(String(20), default=EstadoCompra.PENDIENTE.value)

    detalles = relationship("DetalleCompra", back_populates="compra", cascade="all, delete-orphan")

class DetalleCompra(Base):
    __tablename__ = "detalle_compras"

    id = Column(Integer, primary_key=True, index=True)
    compra_id = Column(Integer, ForeignKey("compras.id"), nullable=False)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=False)
    cantidad = Column(Integer, nullable=False)
    costo_unitario = Column(Float, nullable=False)

    compra = relationship("Compra", back_populates="detalles")
    producto = relationship("Producto")

class MovimientoInventario(Base):
    __tablename__ = "movimientos_inventario"

    id = Column(Integer, primary_key=True, index=True)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=False)
    tipo = Column(String(20), nullable=False)  # Entrada, Salida, Ajuste
    cantidad = Column(Integer, nullable=False)
    motivo = Column(String(300), nullable=False)
    fecha = Column(DateTime, default=datetime.utcnow)
    referencia_tipo = Column(String(50), nullable=True)  # Compra, Pedido, Ajuste Manual
    referencia_id = Column(Integer, nullable=True)

    producto = relationship("Producto", back_populates="movimientos")

class Cotizacion(Base):
    __tablename__ = "cotizaciones"

    id = Column(Integer, primary_key=True, index=True)
    cliente_nombre = Column(String(200), nullable=False)
    cliente_contacto = Column(String(100), nullable=True)
    tipo_cliente = Column(String(10), default=TipoCliente.B2C.value)  # B2C o B2B
    estado = Column(String(20), default=EstadoCotizacion.PENDIENTE.value)
    fecha = Column(DateTime, default=datetime.utcnow)
    subtotal = Column(Float, default=0.0)
    igv = Column(Float, default=0.0)
    total = Column(Float, default=0.0)

    detalles = relationship("DetalleCotizacion", back_populates="cotizacion", cascade="all, delete-orphan")

class DetalleCotizacion(Base):
    __tablename__ = "detalle_cotizaciones"

    id = Column(Integer, primary_key=True, index=True)
    cotizacion_id = Column(Integer, ForeignKey("cotizaciones.id"), nullable=False)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=True)
    pack_id = Column(Integer, ForeignKey("packs.id"), nullable=True)
    descripcion_libre = Column(String(250), nullable=True)
    cantidad = Column(Integer, nullable=False, default=1)
    precio_unitario = Column(Float, nullable=False, default=0.0)
    subtotal = Column(Float, nullable=False, default=0.0)

    cotizacion = relationship("Cotizacion", back_populates="detalles")
    producto = relationship("Producto")
    pack = relationship("Pack")

class Pedido(Base):
    __tablename__ = "pedidos"

    id = Column(Integer, primary_key=True, index=True)
    cotizacion_origen_id = Column(Integer, ForeignKey("cotizaciones.id"), nullable=True)
    cliente_nombre = Column(String(200), nullable=False)
    cliente_contacto = Column(String(100), nullable=True)
    canal = Column(String(30), default=CanalPedido.DELIVERY.value)
    direccion_envio = Column(String(300), nullable=True)
    estado = Column(String(20), default=EstadoPedido.PENDIENTE.value)
    metodo_pago = Column(String(30), default=MetodoPago.POR_DEFINIR.value)
    pago_completo = Column(Boolean, default=False)
    fecha = Column(DateTime, default=datetime.utcnow)
    subtotal = Column(Float, default=0.0)
    igv = Column(Float, default=0.0)
    total = Column(Float, default=0.0)

    detalles = relationship("DetallePedido", back_populates="pedido", cascade="all, delete-orphan")
    cotizacion_origen = relationship("Cotizacion")

class DetallePedido(Base):
    __tablename__ = "detalle_pedidos"

    id = Column(Integer, primary_key=True, index=True)
    pedido_id = Column(Integer, ForeignKey("pedidos.id"), nullable=False)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=True)
    pack_id = Column(Integer, ForeignKey("packs.id"), nullable=True)
    descripcion_libre = Column(String(250), nullable=True)
    cantidad = Column(Integer, nullable=False, default=1)
    precio_unitario = Column(Float, nullable=False, default=0.0)
    subtotal = Column(Float, nullable=False, default=0.0)

    pedido = relationship("Pedido", back_populates="detalles")
    producto = relationship("Producto")
    pack = relationship("Pack")

class Configuracion(Base):
    __tablename__ = "configuracion"

    id = Column(Integer, primary_key=True, index=True)
    nombre_negocio = Column(String(150), default="Perfumería Royalty")
    logo_url = Column(String(500), nullable=True)
    igv_activo = Column(Boolean, default=True)
    igv_porcentaje = Column(Float, default=18.00)
