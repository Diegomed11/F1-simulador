@echo off
setlocal
pushd "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Falta el entorno de Python. Consulta "Arrancar el simulador" en README.md.
    pause
    popd
    exit /b 1
)
".venv\Scripts\python.exe" backend\pitwall\exposicion.py %*
set "estado=%errorlevel%"
popd
pause
exit /b %estado%
