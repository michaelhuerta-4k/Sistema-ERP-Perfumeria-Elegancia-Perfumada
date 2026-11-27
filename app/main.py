import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine, Base, migrar_columnas
from app.seed import seed_database
from app.routers import (
    productos, packs, compras, cotizaciones,
    pedidos, inventario, dashboard, configuracion
)

# Crear tablas
Base.metadata.create_all(bind=engine)
migrar_columnas()

# Sembrar datos iniciales si la BD está vacía
seed_database()

app = FastAPI(
    title="ERP Perfumería — B2C & B2B",
    description="Sistema ERP para negocio de perfumería con control de inventario por tramos de volumen, compras, cotizador, pedidos y dashboard.",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Incluir routers
app.include_router(dashboard.router)
app.include_router(productos.router)
app.include_router(packs.router)
app.include_router(compras.router)
app.include_router(cotizaciones.router)
app.include_router(pedidos.router)
app.include_router(inventario.router)
app.include_router(configuracion.router)

# Estáticos
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(os.path.join(STATIC_DIR, "uploads"), exist_ok=True)
os.makedirs(os.path.join(STATIC_DIR, "js"), exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/", include_in_schema=False)
def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))
