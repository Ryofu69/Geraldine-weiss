@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Analizador DGI - Geraldine Weiss

echo ==================================================
echo   Iniciando Analizador DGI (Geraldine Weiss)...
echo   Se abrira automaticamente en tu navegador.
echo   (Cierra esta ventana para detener la app)
echo ==================================================
echo.

where py >nul 2>nul
if %errorlevel%==0 (
    py -m streamlit run Analizador.py
) else (
    python -m streamlit run Analizador.py
)

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] No se pudo iniciar la aplicacion. Revisa el mensaje anterior.
    pause
)
