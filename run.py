import uvicorn

if __name__ == "__main__":
    print("=" * 60)
    print("  ERP PERFUMERÍA — SISTEMA DE GESTIÓN B2B & B2C")
    print("  Iniciando servidor en http://localhost:8000")
    print("  Documentación Swagger en http://localhost:8000/docs")
    print("=" * 60)
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
