from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field

# --- PRODUCTO ---
class ProductoBase(BaseModel):
    sku: str
    nombre: str
    marca: str
    categoria: str = "A"
    precio_b2c: float = 0.0
    precio_b2b_6: float = 0.0
    precio_b2b_12: float = 0.0
    es_consultar: bool = False
    stock_actual: int = 0
    stock_minimo: int = 5
    ubicacion: Optional[str] = None
    activo: bool = True
    imagen_url: Optional[str] = None

class ProductoCreate(ProductoBase):
    pass

class ProductoUpdate(BaseModel):
    sku: Optional[str] = None
    nombre: Optional[str] = None
    marca: Optional[str] = None
    categoria: Optional[str] = None
    precio_b2c: Optional[float] = None
    precio_b2b_6: Optional[float] = None
    precio_b2b_12: Optional[float] = None
    es_consultar: Optional[bool] = None
    stock_actual: Optional[int] = None
    stock_minimo: Optional[int] = None
    ubicacion: Optional[str] = None
    activo: Optional[bool] = None
    imagen_url: Optional[str] = None

class ProductoResponse(ProductoBase):
    id: int

    class Config:
        from_attributes = True

# --- PACK & PACK ITEMS ---
class PackItemBase(BaseModel):
    producto_id: int
    cantidad: int = 1

class PackItemCreate(PackItemBase):
    pass

class PackItemResponse(PackItemBase):
    id: int
    producto: Optional[ProductoResponse] = None

    class Config:
        from_attributes = True

class PackBase(BaseModel):
    nombre: str
    precio: float
    activo: bool = True

class PackCreate(PackBase):
    items: List[PackItemCreate]

class PackResponse(PackBase):
    id: int
    items: List[PackItemResponse] = []

    class Config:
        from_attributes = True

# --- MOVIMIENTO INVENTARIO ---
class MovimientoInventarioBase(BaseModel):
    producto_id: int
    tipo: str  # Entrada, Salida, Ajuste
    cantidad: int
    motivo: str
    referencia_tipo: Optional[str] = None
    referencia_id: Optional[int] = None

class MovimientoInventarioCreate(MovimientoInventarioBase):
    pass

class MovimientoInventarioResponse(MovimientoInventarioBase):
    id: int
    fecha: datetime
    producto: Optional[ProductoResponse] = None

    class Config:
        from_attributes = True

class AjusteStockRequest(BaseModel):
    producto_id: int
    nuevo_stock: int
    motivo: str

# --- COMPRA ---
class DetalleCompraBase(BaseModel):
    producto_id: int
    cantidad: int
    costo_unitario: float

class DetalleCompraCreate(DetalleCompraBase):
    pass

class DetalleCompraResponse(DetalleCompraBase):
    id: int
    producto: Optional[ProductoResponse] = None

    class Config:
        from_attributes = True

class CompraBase(BaseModel):
    proveedor: str
    fecha: Optional[datetime] = None

class CompraCreate(CompraBase):
    detalles: List[DetalleCompraCreate]

class CompraResponse(CompraBase):
    id: int
    fecha: datetime
    estado: str
    detalles: List[DetalleCompraResponse] = []
    total_costo: Optional[float] = 0.0

    class Config:
        from_attributes = True

# --- COTIZACIÓN ---
class DetalleCotizacionBase(BaseModel):
    producto_id: Optional[int] = None
    pack_id: Optional[int] = None
    descripcion_libre: Optional[str] = None
    cantidad: int = 1
    precio_unitario: Optional[float] = None
    subtotal: Optional[float] = None

class DetalleCotizacionCreate(DetalleCotizacionBase):
    pass

class DetalleCotizacionResponse(DetalleCotizacionBase):
    id: int
    producto: Optional[ProductoResponse] = None
    pack: Optional[PackResponse] = None

    class Config:
        from_attributes = True

class CotizacionBase(BaseModel):
    cliente_nombre: str
    cliente_contacto: Optional[str] = None
    tipo_cliente: str = "B2C"  # B2C o B2B

class CotizacionCreate(CotizacionBase):
    detalles: List[DetalleCotizacionCreate]

class CotizacionUpdateEstado(BaseModel):
    estado: str  # Pendiente, Aprobada, Rechazada

class CotizacionResponse(CotizacionBase):
    id: int
    estado: str
    fecha: datetime
    subtotal: Optional[float] = 0.0
    igv: Optional[float] = 0.0
    total: float
    detalles: List[DetalleCotizacionResponse] = []

    class Config:
        from_attributes = True

# --- PEDIDO ---
class DetallePedidoBase(BaseModel):
    producto_id: Optional[int] = None
    pack_id: Optional[int] = None
    descripcion_libre: Optional[str] = None
    cantidad: int = 1
    precio_unitario: Optional[float] = None
    subtotal: Optional[float] = None

class DetallePedidoCreate(DetallePedidoBase):
    pass

class DetallePedidoResponse(DetallePedidoBase):
    id: int
    producto: Optional[ProductoResponse] = None
    pack: Optional[PackResponse] = None

    class Config:
        from_attributes = True

class PedidoBase(BaseModel):
    cliente_nombre: str
    cliente_contacto: Optional[str] = None
    canal: str = "Delivery"
    direccion_envio: Optional[str] = None
    metodo_pago: str = "Por definir"
    pago_completo: bool = False

class PedidoCreate(PedidoBase):
    cotizacion_origen_id: Optional[int] = None
    detalles: List[DetallePedidoCreate]

class PedidoUpdateEstado(BaseModel):
    estado: str  # Pendiente, Confirmado, Enviado, Entregado, Cancelado

class PedidoUpdateInfo(BaseModel):
    canal: Optional[str] = None
    direccion_envio: Optional[str] = None
    metodo_pago: Optional[str] = None
    pago_completo: Optional[bool] = None

class PedidoUpdate(BaseModel):
    cliente_nombre: Optional[str] = None
    cliente_contacto: Optional[str] = None
    canal: Optional[str] = None
    direccion_envio: Optional[str] = None
    metodo_pago: Optional[str] = None
    pago_completo: Optional[bool] = None
    detalles: Optional[List[DetallePedidoCreate]] = None

class PedidoResponse(PedidoBase):
    id: int
    cotizacion_origen_id: Optional[int] = None
    estado: str
    fecha: datetime
    subtotal: Optional[float] = 0.0
    igv: Optional[float] = 0.0
    total: float
    detalles: List[DetallePedidoResponse] = []

    class Config:
        from_attributes = True

# --- CONFIGURACION ---
class ConfiguracionBase(BaseModel):
    nombre_negocio: str = "Perfumería Royalty"
    logo_url: Optional[str] = None
    igv_activo: bool = True
    igv_porcentaje: float = 18.00

class ConfiguracionUpdate(BaseModel):
    nombre_negocio: Optional[str] = None
    igv_activo: Optional[bool] = None
    igv_porcentaje: Optional[float] = None

class ConfiguracionResponse(ConfiguracionBase):
    id: int

    class Config:
        from_attributes = True

# --- PRECIO CALCULATION HELPER ---
class PrecioConsultaRequest(BaseModel):
    producto_id: int
    cantidad: int

class PrecioConsultaResponse(BaseModel):
    producto_id: int
    cantidad: int
    es_consultar: bool
    tramo_aplicado: str
    precio_unitario: Optional[float]
