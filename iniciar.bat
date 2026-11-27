@echo off
call .venv\Scripts\activate.bat
start http://localhost:8000
python run.py
