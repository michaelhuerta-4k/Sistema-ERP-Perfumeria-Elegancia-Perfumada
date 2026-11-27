from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Pack, PackItem, Producto
from app.schemas import PackCreate, PackResponse

router = APIRouter(prefix="/packs", tags=["Packs y Combos"])

@router.get("", response_model=List[PackResponse])
def listar_packs(solo_activos: bool = True, db: Session = Depends(get_db)):
    query = db.query(Pack)
    if solo_activos:
        query = query.filter(Pack.activo == True)
    return query.order_by(Pack.nombre.asc()).all()

@router.get("/{pack_id}", response_model=PackResponse)
def obtener_pack(pack_id: int, db: Session = Depends(get_db)):
    pack = db.query(Pack).filter(Pack.id == pack_id).first()
    if not pack:
        raise HTTPException(status_code=404, detail="Pack no encontrado")
    return pack

@router.post("", response_model=PackResponse, status_code=201)
def crear_pack(datos: PackCreate, db: Session = Depends(get_db)):
    if not datos.items:
        raise HTTPException(status_code=400, detail="Un pack debe contener al menos un producto componente.")
    
    pack = Pack(
        nombre=datos.nombre.strip(),
        precio=datos.precio,
        activo=datos.activo
    )
    db.add(pack)
    db.flush()

    for it in datos.items:
        prod = db.query(Producto).filter(Producto.id == it.producto_id).first()
        if not prod:
            raise HTTPException(status_code=404, detail=f"Producto con ID {it.producto_id} no existe.")
        
        pack_item = PackItem(
            pack_id=pack.id,
            producto_id=it.producto_id,
            cantidad=it.cantidad
        )
        db.add(pack_item)

    db.commit()
    db.refresh(pack)
    return pack

@router.put("/{pack_id}", response_model=PackResponse)
def actualizar_pack(pack_id: int, datos: PackCreate, db: Session = Depends(get_db)):
    pack = db.query(Pack).filter(Pack.id == pack_id).first()
    if not pack:
        raise HTTPException(status_code=404, detail="Pack no encontrado")

    pack.nombre = datos.nombre.strip()
    pack.precio = datos.precio
    pack.activo = datos.activo

    # Reemplazar items
    db.query(PackItem).filter(PackItem.pack_id == pack.id).delete()
    for it in datos.items:
        prod = db.query(Producto).filter(Producto.id == it.producto_id).first()
        if not prod:
            raise HTTPException(status_code=404, detail=f"Producto con ID {it.producto_id} no existe.")
        db.add(PackItem(pack_id=pack.id, producto_id=it.producto_id, cantidad=it.cantidad))

    db.commit()
    db.refresh(pack)
    return pack

@router.delete("/{pack_id}")
def eliminar_pack(pack_id: int, db: Session = Depends(get_db)):
    pack = db.query(Pack).filter(Pack.id == pack_id).first()
    if not pack:
        raise HTTPException(status_code=404, detail="Pack no encontrado")
    pack.activo = False
    db.commit()
    return {"message": f"Pack '{pack.nombre}' desactivado"}
