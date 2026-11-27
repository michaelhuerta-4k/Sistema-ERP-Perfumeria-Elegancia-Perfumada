import os
import shutil
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Configuracion, Producto, Pack, PackItem, Compra, DetalleCompra,
    MovimientoInventario, Cotizacion, DetalleCotizacion, Pedido, DetallePedido
)
from app.schemas import ConfiguracionResponse, ConfiguracionUpdate

router = APIRouter(prefix="/configuracion", tags=["Configuración"])

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

def obtener_o_crear_config(db: Session) -> Configuracion:
    cfg = db.query(Configuracion).first()
    if not cfg:
        cfg = Configuracion(
            nombre_negocio="Perfumería Royalty",
            logo_url=None,
            igv_activo=True,
            igv_porcentaje=18.00
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    # Migración: asegurar campos nuevos si ya existía el registro
    if cfg.igv_activo is None:
        cfg.igv_activo = True
    if cfg.igv_porcentaje is None:
        cfg.igv_porcentaje = 18.00
    return cfg

@router.get("", response_model=ConfiguracionResponse)
def get_configuracion(db: Session = Depends(get_db)):
    return obtener_o_crear_config(db)

@router.put("", response_model=ConfiguracionResponse)
def update_configuracion(datos: ConfiguracionUpdate, db: Session = Depends(get_db)):
    cfg = obtener_o_crear_config(db)
    if datos.nombre_negocio is not None:
        cfg.nombre_negocio = datos.nombre_negocio.strip()
    if datos.igv_activo is not None:
        cfg.igv_activo = datos.igv_activo
    if datos.igv_porcentaje is not None:
        if datos.igv_porcentaje < 0 or datos.igv_porcentaje > 100:
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="El porcentaje de IGV debe estar entre 0 y 100.")
        cfg.igv_porcentaje = datos.igv_porcentaje
    db.commit()
    db.refresh(cfg)
    return cfg

@router.post("/logo")
async def subir_logo_negocio(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    cfg = obtener_o_crear_config(db)
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp", ".svg"]:
        raise HTTPException(status_code=400, detail="Formato no soportado. Use JPG, PNG, WEBP o SVG.")

    filename = f"logo_negocio_{file.filename}"
    safe_filename = "".join(c for c in filename if c.isalnum() or c in "._-")
    filepath = os.path.join(UPLOAD_DIR, safe_filename)

    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    rel_url = f"/static/uploads/{safe_filename}"
    cfg.logo_url = rel_url
    db.commit()
    db.refresh(cfg)

    return {"message": "Logo actualizado", "logo_url": rel_url}

@router.post("/reset-database")
@router.delete("/reset-database")
def reset_database(db: Session = Depends(get_db)):
    """
    Borra todos los registros operativos (Productos, Packs, Compras, Cotizaciones, Pedidos, Kardex),
    dejando la base vacía para cargar datos reales.
    NO afecta la tabla de Configuración (nombre del negocio ni logo).
    """
    db.query(MovimientoInventario).delete()
    db.query(DetallePedido).delete()
    db.query(Pedido).delete()
    db.query(DetalleCotizacion).delete()
    db.query(Cotizacion).delete()
    db.query(DetalleCompra).delete()
    db.query(Compra).delete()
    db.query(PackItem).delete()
    db.query(Pack).delete()
    db.query(Producto).delete()
    db.commit()
    return {"message": "Base de datos reiniciada con éxito. Registros operativos eliminados, configuración preservada."}
