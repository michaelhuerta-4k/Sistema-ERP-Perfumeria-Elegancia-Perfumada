import os
import shutil
import io
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import pandas as pd

from app.database import get_db
from app.models import Producto, MovimientoInventario, TipoMovimiento
from app.schemas import (
    ProductoCreate, ProductoUpdate, ProductoResponse,
    PrecioConsultaResponse
)
from app.logic import precio_para_cantidad

router = APIRouter(prefix="/productos", tags=["Productos"])

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.get("", response_model=List[ProductoResponse])
def listar_productos(
    categoria: Optional[str] = None,
    stock_bajo: bool = False,
    buscar: Optional[str] = None,
    solo_activos: bool = True,
    db: Session = Depends(get_db)
):
    query = db.query(Producto)
    if solo_activos:
        query = query.filter(Producto.activo == True)
    if categoria:
        query = query.filter(Producto.categoria == categoria.upper())
    if stock_bajo:
        query = query.filter(Producto.stock_actual <= Producto.stock_minimo)
    if buscar:
        search_filter = f"%{buscar}%"
        query = query.filter(
            (Producto.nombre.ilike(search_filter)) |
            (Producto.marca.ilike(search_filter)) |
            (Producto.sku.ilike(search_filter))
        )
    return query.order_by(Producto.nombre.asc()).all()

@router.get("/exportar")
def exportar_productos_excel(db: Session = Depends(get_db)):
    productos = db.query(Producto).order_by(Producto.sku.asc()).all()
    data = []
    for p in productos:
        data.append({
            "SKU": p.sku,
            "Nombre": p.nombre,
            "Marca": p.marca,
            "Categoría": p.categoria,
            "Precio B2C": p.precio_b2c,
            "Precio B2B (6-11)": p.precio_b2b_6,
            "Precio B2B (12+)": p.precio_b2b_12,
            "Es Consultar": "SÍ" if p.es_consultar else "NO",
            "Stock Actual": p.stock_actual,
            "Stock Mínimo": p.stock_minimo,
            "Ubicación": p.ubicacion or "",
            "Activo": "SÍ" if p.activo else "NO"
        })

    df = pd.DataFrame(data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Productos")
    output.seek(0)

    headers = {"Content-Disposition": "attachment; filename=inventario_productos.xlsx"}
    return StreamingResponse(
        output,
        headers=headers,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

@router.get("/plantilla-excel")
def descargar_plantilla_excel():
    ejemplos = [
        {
            "sku": "LAT-ASAD-100",
            "nombre": "Asad Eau De Parfum 100ml",
            "marca": "Lattafa",
            "categoria": "A",
            "precio_b2c": 135.0,
            "precio_b2b_6": 105.0,
            "precio_b2b_12": 95.0,
            "es_consultar": "NO",
            "stock_actual": 25,
            "stock_minimo": 6,
            "ubicacion": "Estante A1"
        },
        {
            "sku": "RAS-HAWAS-100",
            "nombre": "Hawas for Him 100ml",
            "marca": "Rasasi",
            "categoria": "A",
            "precio_b2c": 195.0,
            "precio_b2b_6": 165.0,
            "precio_b2b_12": 150.0,
            "es_consultar": "NO",
            "stock_actual": 12,
            "stock_minimo": 4,
            "ubicacion": "Estante A2"
        },
        {
            "sku": "DIOR-SAUV-100",
            "nombre": "Sauvage Eau de Toilette 100ml",
            "marca": "Dior",
            "categoria": "D",
            "precio_b2c": 520.0,
            "precio_b2b_6": 470.0,
            "precio_b2b_12": 440.0,
            "es_consultar": "SÍ",
            "stock_actual": 3,
            "stock_minimo": 2,
            "ubicacion": "Vitrina D1"
        }
    ]
    df = pd.DataFrame(ejemplos)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Plantilla_Productos")
    output.seek(0)

    headers = {"Content-Disposition": "attachment; filename=plantilla_carga_productos.xlsx"}
    return StreamingResponse(
        output,
        headers=headers,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

@router.get("/{producto_id}", response_model=ProductoResponse)
def obtener_producto(producto_id: int, db: Session = Depends(get_db)):
    prod = db.query(Producto).filter(Producto.id == producto_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return prod

@router.post("", response_model=ProductoResponse, status_code=201)
def crear_producto(datos: ProductoCreate, db: Session = Depends(get_db)):
    existente = db.query(Producto).filter(Producto.sku == datos.sku.strip()).first()
    if existente:
        raise HTTPException(status_code=400, detail=f"El SKU '{datos.sku}' ya está registrado.")
    
    prod = Producto(
        sku=datos.sku.strip().upper(),
        nombre=datos.nombre.strip(),
        marca=datos.marca.strip(),
        categoria=datos.categoria.strip().upper(),
        precio_b2c=datos.precio_b2c,
        precio_b2b_6=datos.precio_b2b_6,
        precio_b2b_12=datos.precio_b2b_12,
        es_consultar=datos.es_consultar,
        stock_actual=datos.stock_actual,
        stock_minimo=datos.stock_minimo,
        ubicacion=datos.ubicacion,
        activo=datos.activo,
        imagen_url=datos.imagen_url
    )
    db.add(prod)
    db.commit()
    db.refresh(prod)

    # Si se creó con stock inicial > 0, registrar movimiento inicial
    if prod.stock_actual > 0:
        mov = MovimientoInventario(
            producto_id=prod.id,
            tipo=TipoMovimiento.ENTRADA.value,
            cantidad=prod.stock_actual,
            motivo="Inventario inicial de alta de producto",
            referencia_tipo="Ajuste Manual",
            referencia_id=prod.id
        )
        db.add(mov)
        db.commit()

    return prod

@router.put("/{producto_id}", response_model=ProductoResponse)
def actualizar_producto(producto_id: int, datos: ProductoUpdate, db: Session = Depends(get_db)):
    prod = db.query(Producto).filter(Producto.id == producto_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    
    update_data = datos.model_dump(exclude_unset=True)
    
    # Validar SKU único si se cambia
    if "sku" in update_data and update_data["sku"]:
        sku_clean = update_data["sku"].strip().upper()
        if sku_clean != prod.sku:
            existente = db.query(Producto).filter(Producto.sku == sku_clean).first()
            if existente:
                raise HTTPException(status_code=400, detail=f"El SKU '{sku_clean}' ya está en uso.")
            update_data["sku"] = sku_clean

    if "categoria" in update_data and update_data["categoria"]:
        update_data["categoria"] = update_data["categoria"].strip().upper()

    for key, value in update_data.items():
        setattr(prod, key, value)
        
    db.commit()
    db.refresh(prod)
    return prod

@router.delete("/{producto_id}")
def eliminar_producto(producto_id: int, db: Session = Depends(get_db)):
    prod = db.query(Producto).filter(Producto.id == producto_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    
    # Desactivación lógica para preservar integridad referencial de pedidos y movimientos
    prod.activo = False
    db.commit()
    return {"message": f"Producto '{prod.nombre}' desactivado correctamente"}

@router.post("/{producto_id}/foto")
async def subir_foto_producto(
    producto_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    prod = db.query(Producto).filter(Producto.id == producto_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp", ".gif"]:
        raise HTTPException(status_code=400, detail="Formato no soportado. Use JPG, PNG o WEBP.")
    
    filename = f"prod_{prod.id}_{int(os.path.getmtime(UPLOAD_DIR) if os.path.exists(UPLOAD_DIR) else 0)}_{file.filename}"
    # Limpiar nombre para evitar caracteres raros
    safe_filename = "".join(c for c in filename if c.isalnum() or c in "._-")
    filepath = os.path.join(UPLOAD_DIR, safe_filename)
    
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    rel_url = f"/static/uploads/{safe_filename}"
    prod.imagen_url = rel_url
    db.commit()
    db.refresh(prod)
    
    return {"message": "Foto subida exitosamente", "imagen_url": rel_url}

@router.get("/{producto_id}/precio-para-cantidad", response_model=PrecioConsultaResponse)
def calcular_precio_producto(
    producto_id: int,
    cantidad: int = Query(..., ge=1),
    db: Session = Depends(get_db)
):
    prod = db.query(Producto).filter(Producto.id == producto_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    
    precio, tramo = precio_para_cantidad(prod, cantidad)
    return PrecioConsultaResponse(
        producto_id=prod.id,
        cantidad=cantidad,
        es_consultar=prod.es_consultar,
        tramo_aplicado=tramo,
        precio_unitario=precio
    )

# --- EXCEL IMPORT / EXPORT ---

@router.post("/importar")
async def importar_productos_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Importación masiva con validación y upsert por SKU.
    Columnas requeridas:
    sku, nombre, marca, categoria, precio_b2c, precio_b2b_6, precio_b2b_12, es_consultar, stock_actual, stock_minimo
    """
    if not (file.filename.endswith(".xlsx") or file.filename.endswith(".xls")):
        raise HTTPException(status_code=400, detail="El archivo debe ser un libro Excel (.xlsx o .xls)")

    contents = await file.read()
    try:
        df = pd.read_excel(io.BytesIO(contents))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error al leer el archivo Excel: {str(e)}")

    # Normalizar nombres de columnas (minúsculas, sin espacios)
    df.columns = [str(col).strip().lower().replace(" ", "_") for col in df.columns]

    columnas_esperadas = [
        "sku", "nombre", "marca", "categoria",
        "precio_b2c", "precio_b2b_6", "precio_b2b_12",
        "es_consultar", "stock_actual", "stock_minimo"
    ]
    faltantes = [c for c in columnas_esperadas if c not in df.columns]
    if faltantes:
        raise HTTPException(
            status_code=400,
            detail=f"Faltan columnas requeridas en el Excel: {', '.join(faltantes)}"
        )

    creados = 0
    actualizados = 0
    errores = []

    for index, row in df.iterrows():
        fila_num = index + 2  # Fila 1 en excel son encabezados
        try:
            sku_val = str(row["sku"]).strip().upper()
            if not sku_val or sku_val == "NAN":
                errores.append({"fila": fila_num, "sku": "", "motivo": "SKU vacío o inválido"})
                continue

            nombre_val = str(row["nombre"]).strip()
            marca_val = str(row["marca"]).strip()
            cat_val = str(row["categoria"]).strip().upper()

            if cat_val not in ["A", "D", "S"]:
                errores.append({
                    "fila": fila_num,
                    "sku": sku_val,
                    "motivo": f"Categoría '{cat_val}' inválida. Debe ser A (Árabe), D (Diseñador) o S (Sets)"
                })
                continue

            # Parsear números
            try:
                p_b2c = float(row["precio_b2c"]) if pd.notna(row["precio_b2c"]) else 0.0
                p_b2b_6 = float(row["precio_b2b_6"]) if pd.notna(row["precio_b2b_6"]) else 0.0
                p_b2b_12 = float(row["precio_b2b_12"]) if pd.notna(row["precio_b2b_12"]) else 0.0
                stk_act = int(row["stock_actual"]) if pd.notna(row["stock_actual"]) else 0
                stk_min = int(row["stock_minimo"]) if pd.notna(row["stock_minimo"]) else 5
            except ValueError:
                errores.append({"fila": fila_num, "sku": sku_val, "motivo": "Precios o stocks con valores no numéricos"})
                continue

            if p_b2c < 0 or p_b2b_6 < 0 or p_b2b_12 < 0 or stk_act < 0 or stk_min < 0:
                errores.append({"fila": fila_num, "sku": sku_val, "motivo": "Precios o stocks no pueden ser negativos"})
                continue

            # Boolean consultar
            es_cons = False
            if pd.notna(row["es_consultar"]):
                cons_str = str(row["es_consultar"]).strip().lower()
                es_cons = cons_str in ["true", "1", "si", "sí", "yes"]

            ubicacion_val = str(row.get("ubicacion", "")).strip() if pd.notna(row.get("ubicacion")) else None

            # Upsert
            existente = db.query(Producto).filter(Producto.sku == sku_val).first()
            if existente:
                existente.nombre = nombre_val
                existente.marca = marca_val
                existente.categoria = cat_val
                existente.precio_b2c = p_b2c
                existente.precio_b2b_6 = p_b2b_6
                existente.precio_b2b_12 = p_b2b_12
                existente.es_consultar = es_cons
                existente.stock_minimo = stk_min
                if ubicacion_val:
                    existente.ubicacion = ubicacion_val
                
                # Si el stock cambió en la planilla, registrar movimiento de ajuste
                if existente.stock_actual != stk_act:
                    delta = stk_act - existente.stock_actual
                    existente.stock_actual = stk_act
                    mov = MovimientoInventario(
                        producto_id=existente.id,
                        tipo=TipoMovimiento.AJUSTE.value,
                        cantidad=abs(delta),
                        motivo=f"Ajuste por importación masiva Excel (Delta: {delta:+d})",
                        referencia_tipo="Ajuste Manual",
                        referencia_id=existente.id
                    )
                    db.add(mov)

                actualizados += 1
            else:
                nuevo = Producto(
                    sku=sku_val,
                    nombre=nombre_val,
                    marca=marca_val,
                    categoria=cat_val,
                    precio_b2c=p_b2c,
                    precio_b2b_6=p_b2b_6,
                    precio_b2b_12=p_b2b_12,
                    es_consultar=es_cons,
                    stock_actual=stk_act,
                    stock_minimo=stk_min,
                    ubicacion=ubicacion_val,
                    activo=True
                )
                db.add(nuevo)
                db.flush() # para obtener nuevo.id
                if stk_act > 0:
                    mov = MovimientoInventario(
                        producto_id=nuevo.id,
                        tipo=TipoMovimiento.ENTRADA.value,
                        cantidad=stk_act,
                        motivo="Inventario inicial por importación Excel",
                        referencia_tipo="Ajuste Manual",
                        referencia_id=nuevo.id
                    )
                    db.add(mov)
                creados += 1

        except Exception as ex:
            errores.append({"fila": fila_num, "sku": str(row.get("sku", "")), "motivo": str(ex)})

    db.commit()
    return {
        "status": "success",
        "resumen": {
            "total_procesadas": len(df),
            "creados": creados,
            "actualizados": actualizados,
            "errores_conteo": len(errores),
            "errores": errores
        }
    }
