# ERP Perfumería Royalty — B2C & B2B por Volumen

Sistema ERP mínimo funcional para negocio de perfumes desarrollado según la especificación técnica de trabajo de curso. Administra ventas unitarias (**B2C**) y por volumen (**B2B** con quiebres en 6–11 y 12+ unidades), combos/packs con descuento de stock multinivel, compras, cotizador comercial interactivo, control de pedidos, auditoría de inventario (Kardex) y dashboard en tiempo real con exportación e importación Excel.

---

## 1. Stack Tecnológico

- **Backend:** Python 3.12 + FastAPI + Uvicorn
- **Base de Datos:** SQLite + SQLAlchemy ORM
- **Hojas de Cálculo:** pandas + openpyxl (importación con upsert y exportación `.xlsx`)
- **Frontend:** Single Page Application (SPA) con Tailwind CSS + Lucide Icons + Chart.js
- **Almacenamiento Multimedia:** Carga local en `/static/uploads/` para fotos de perfumes y logo del negocio

---

## 2. Estructura del Proyecto

```
erp perfumeria/
├── app/
│   ├── __init__.py
│   ├── database.py              # Motor SQLite y SessionLocal de SQLAlchemy
│   ├── models.py                # Modelos ORM (Producto, Pack, Compra, Cotizacion, Pedido, etc.)
│   ├── schemas.py               # Esquemas Pydantic para validación y serialización
│   ├── logic.py                 # Reglas de negocio: precio_para_cantidad, transiciones de stock
│   ├── seed.py                  # Poblador de catálogo inicial realista (Árabes, Diseñador, Sets)
│   ├── routers/
│   │   ├── productos.py         # CRUD, carga de fotos, import/export Excel, plantilla
│   │   ├── packs.py             # Gestión de combos y packs compuestos
│   │   ├── compras.py           # Registro de compras, recepción (+stock) y anulación
│   │   ├── cotizaciones.py      # Cotizador automático por tramos y conversión a pedido
│   │   ├── pedidos.py           # Control de estados, resta/reversión de stock y canales
│   │   ├── inventario.py        # Kardex de trazabilidad y ajustes manuales
│   │   ├── dashboard.py         # KPIs, gráficos, alertas ROP y top 5 vendidos
│   │   └── configuracion.py     # Nombre comercial y logo
│   └── static/
│       ├── index.html           # Interfaz de usuario interactiva y responsiva
│       ├── js/app.js            # Controlador JavaScript y llamadas a la API
│       └── uploads/             # Directorio de fotos y logotipos
├── perfumeria.db                # Base de datos SQLite local
├── requirements.txt             # Dependencias del proyecto
├── run.py                       # Script de arranque del servidor
└── test_system.py               # Suite de pruebas automatizadas del ERP
```

---

## 3. Puesta en Marcha

### 3.1 Requisitos previos
- Python 3.10 o superior (instalado en el sistema).

### 3.2 Instalación y Ejecución
1. Activar el entorno virtual o instalar dependencias:
   ```powershell
   pip install -r requirements.txt
   ```
2. Ejecutar la aplicación:
   ```powershell
   python run.py
   ```
3. Abrir en el navegador:
   - **Aplicación Web (ERP):** [http://localhost:8000](http://localhost:8000)
   - **Documentación Interactiva Swagger:** [http://localhost:8000/docs](http://localhost:8000/docs)

*Al iniciar por primera vez, el sistema crea automáticamente las tablas y carga datos muestra de perfumes árabes, diseñador, sets y packs promocionales.*

### 3.3 Ejecución de Pruebas
Para verificar la integridad de todos los módulos y reglas de negocio:
```powershell
python test_system.py
```

---

## 4. Módulos y Reglas de Negocio Implementadas

### 4.1 Inventario & Catálogo
- **Categorías:**
  - `A`: Perfumería Árabe B2B (Lattafa, Rasasi, Afnan, Armaf).
  - `D`: Perfumería Diseñador B2C (Dior, Chanel, Versace, JPG).
  - `S`: Sets y Body Sprays (Victoria's Secret, Bath & Body Works).
- **Regla de Tramos de Precios (`precio_para_cantidad`):**
  - `< 6 unidades` $\rightarrow$ `precio_b2c` (precio unitario estándar)
  - `6 ≤ cantidad < 12` $\rightarrow$ `precio_b2b_6` (primer quiebre por volumen)
  - `cantidad ≥ 12` $\rightarrow$ `precio_b2b_12` (precio mayorista B2B)
  - `es_consultar == true` $\rightarrow$ Sin precio automático (bloquea venta directa desatendida; requiere cotización manual caso por caso).
- **Punto de Reorden (ROP):** Alerta automática cuando `stock_actual <= stock_minimo`.
- **Ajustes de inventario manual:** Con justificación obligatoria y registro en Kardex.
- **Fotos de productos:** Subida y visualización en miniatura y detalle.

### 4.2 Packs & Combos
- Permite agrupar 2 o más productos a un precio fijo promocional.
- Al venderse un pack en un pedido, el sistema **descuenta el stock de cada uno de los productos individuales** que lo integran.

### 4.3 Compras (Ingreso de Stock)
- Estado inicial: `Pendiente`.
- Acción **"Recibir Compra"**: suma las cantidades compradas a cada producto y crea un registro `MovimientoInventario` tipo `Entrada` con referencia a la orden.
- Acción **"Anular Compra"**: si la compra ya fue recibida, revierte las unidades del inventario automáticamente.

### 4.4 Cotizador
- Registro de propuestas comerciales con selector B2C / B2B.
- Al ingresar la cantidad, calcula el precio unitario aplicando automáticamente el tramo correspondiente.
- Estados: `Pendiente`, `Aprobada`, `Rechazada`, `Convertida`.
- **Botón "Convertir a Pedido":** Copia exactamente las líneas de la cotización aprobada a un nuevo pedido en estado `Pendiente` y marca la cotización como `Convertida`.

### 4.5 Pedidos & Despachos
- Estados: `Pendiente` $\rightarrow$ `Confirmado` $\rightarrow$ `Enviado` $\rightarrow$ `Entregado` (o `Cancelado`).
- **Confirmación con validación estricta de stock:**
  - Al pasar a `Confirmado`, verifica la disponibilidad real de cada producto (expandiendo packs).
  - Si falta stock, **bloquea la operación** e informa qué productos no tienen existencias suficientes.
  - Si hay stock, **descuenta las unidades** y registra `MovimientoInventario` tipo `Salida`.
- **Cancelación:** Si se cancela un pedido que ya había sido confirmado o enviado, el sistema **restaura el stock** de todos sus productos y genera movimientos tipo `Entrada`.
- Registro de canal logístico (`Shalom`, `Marvisur`, `Recojo`, `Delivery`) y métodos de pago (`Yape`, `Plin`, `BCP`, `BBVA`).

### 4.6 Kardex / Trazabilidad
- Bitácora inmutable de cada alteración de stock (`Entrada`, `Salida`, `Ajuste`).
- Muestra fecha, hora, producto, delta de cantidad, motivo y referencia de origen (Compra #, Pedido # o Ajuste Manual).

### 4.7 Dashboard
- KPIs del mes: Ventas facturadas, compras realizadas, margen bruto y pedidos activos.
- Gráfico dona interactivo de pedidos distribuidos por estado (Chart.js).
- Tabla de alertas de reposición inmediata (Stock actual vs Stock mínimo).
- Lista de cotizaciones pendientes de respuesta.
- Ranking Top 5 productos más vendidos por volumen.

### 4.8 Importación & Exportación Excel
- **Importación masiva (`POST /productos/importar`):**
  - Lee archivos `.xlsx`.
  - Valida columnas, categorías (`A`, `D`, `S`) y valores numéricos positivos.
  - Realiza **upsert**: si el SKU existe, actualiza los datos; si no existe, lo crea.
  - Registra ajustes de inventario si cambia el stock reportado.
  - Devuelve resumen detallado: creados, actualizados y errores por fila.
- **Exportación a Excel (`GET /.../exportar`):**
  - Descarga de inventario completo (`.xlsx`).
  - Reporte de pedidos con detalle de líneas (`.xlsx`).
  - Reporte de compras con detalle de costos (`.xlsx`).
  - Descarga de plantilla oficial de carga masiva (`/productos/plantilla-excel`).
