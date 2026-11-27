import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "perfumeria.db")
SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def migrar_columnas():
    """Asegura que columnas agregadas recientemente existan en tablas SQLite existentes."""
    try:
        with engine.connect() as conn:
            def agregar_columna_si_falta(tabla, columna, tipo_sql):
                try:
                    res = conn.execute(text(f"PRAGMA table_info({tabla})")).fetchall()
                    columnas = [row[1] for row in res]
                    if columnas and columna not in columnas:
                        conn.execute(text(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo_sql}"))
                        conn.commit()
                except Exception:
                    pass

            agregar_columna_si_falta("configuracion", "igv_activo", "BOOLEAN DEFAULT 1")
            agregar_columna_si_falta("configuracion", "igv_porcentaje", "FLOAT DEFAULT 18.0")
            agregar_columna_si_falta("cotizaciones", "subtotal", "FLOAT DEFAULT 0.0")
            agregar_columna_si_falta("cotizaciones", "igv", "FLOAT DEFAULT 0.0")
            agregar_columna_si_falta("pedidos", "subtotal", "FLOAT DEFAULT 0.0")
            agregar_columna_si_falta("pedidos", "igv", "FLOAT DEFAULT 0.0")
            agregar_columna_si_falta("pedidos", "direccion_envio", "VARCHAR(300)")
    except Exception:
        pass

# Ejecutar migración de columnas automáticamente
migrar_columnas()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
