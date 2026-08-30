@echo off
setlocal
cd /d "%~dp0"

set "PY_CMD="
where py >nul 2>nul
if not errorlevel 1 set "PY_CMD=py"

if not defined PY_CMD (
    where python >nul 2>nul
    if not errorlevel 1 set "PY_CMD=python"
)

if not defined PY_CMD (
    echo.
    echo Python nao foi encontrado.
    echo Instale Python 3.10 ou superior e ative a opcao "Add Python to PATH".
    echo.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo A criar o ambiente Python local...
    %PY_CMD% -m venv .venv
    if errorlevel 1 goto :erro
)

echo A verificar e instalar as dependencias...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :erro

echo A iniciar o Editor e visualizador de anexos PDF v2.2...
".venv\Scripts\python.exe" editor_anexos_pdf.py
if errorlevel 1 goto :erro
exit /b 0

:erro
echo.
echo Ocorreu um erro. Consulte as mensagens acima.
echo.
pause
exit /b 1
