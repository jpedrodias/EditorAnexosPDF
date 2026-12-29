@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "PYTHON=.venv\Scripts\python.exe"
if exist "%PYTHON%" goto :dependencias

echo A criar o ambiente Python local...
py -3.14 -V >nul 2>nul
if not errorlevel 1 (
    py -3.14 -m venv .venv
) else (
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3 -m venv .venv
    ) else (
        python -m venv .venv
    )
)
if errorlevel 1 goto :erro

:dependencias
"%PYTHON%" -c "import pymupdf, PIL.Image, PySide6.QtWidgets, PySide6.QtSvg, anexos.editor" >nul 2>nul
if not errorlevel 1 goto :iniciar
echo A instalar as dependencias...
"%PYTHON%" -m pip --disable-pip-version-check install -r requirements.txt
if errorlevel 1 goto :erro

:iniciar
if /i "%~1"=="--preparar" goto :fim
"%PYTHON%" editor_anexos_pdf.py %*
if errorlevel 1 goto :erro
:fim
popd
exit /b 0

:erro
echo.
echo Verifique as mensagens acima. Recomendamos Python 3.14 x64.
popd
pause
exit /b 1
