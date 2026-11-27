@echo off
echo Instalando el ERP, espera un momento...
python -m venv .venv
call .venv\Scripts\activate.bat
pip install -r requirements.txt
echo.
echo Listo! Ahora usa "iniciar.bat" para abrir el sistema.
pause
