@echo off
chcp 65001 >nul
echo ==============================================================
echo   RotaOptima PO - Roteirizacao de Veiculos Capacitados (CVRP)
echo ==============================================================

if exist ".venv\Scripts\streamlit.exe" (
    echo Abrindo interface web com mapa interativo no navegador...
    ".venv\Scripts\streamlit.exe" run app.py
) else (
    echo Configurando ambiente virtual .venv...
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
        "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" -m venv .venv
    ) else (
        python -m venv .venv
    )
    ".venv\Scripts\pip.exe" install -r requirements.txt
    ".venv\Scripts\streamlit.exe" run app.py
)
pause
