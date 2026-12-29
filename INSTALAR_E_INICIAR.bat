@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "BIN=EditorAnexosPDF.bin"
set "PYTHON=%BIN%\ambiente\Scripts\python.exe"
set "PORTABLE=%BIN%\python-3.14.11\tools\python.exe"
set "PYTHONHOME="
set "PYTHONPATH="
set "VIRTUAL_ENV="
set "PIP_CONFIG_FILE=nul"
set "QT_PLUGIN_PATH="
set "QT_QPA_PLATFORM_PLUGIN_PATH="
set "CHECK=import sys,sysconfig;sys.exit(not (sys.version_info[:2]==(3,14) and sysconfig.get_platform()=='win-amd64' and not sysconfig.get_config_var('Py_GIL_DISABLED')))"

if exist "%PYTHON%" (
    "%PYTHON%" -I -B -c "%CHECK%" >nul 2>nul
    if not errorlevel 1 goto :preparar
)
rem Reutilizar instalacoes anteriores completas sem modificar o ambiente do utilizador.
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -I -B -c "import pymupdf, PIL.Image, PySide6.QtWidgets, PySide6.QtSvg" >nul 2>nul
    if not errorlevel 1 (
        set "PYTHON=.venv\Scripts\python.exe"
        goto :iniciar
    )
)
if not exist "%BIN%" (
    mkdir "%BIN%" || goto :erro
)
if exist "%PORTABLE%" goto :portatil
py -3.14 -I -B -c "%CHECK%" >nul 2>nul
if not errorlevel 1 (
    py -3.14 -I -B -m venv "%BIN%\ambiente"
    if errorlevel 1 goto :erro
    goto :preparar
)
python -I -B -c "%CHECK%" >nul 2>nul
if not errorlevel 1 (
    python -I -B -m venv "%BIN%\ambiente"
    if errorlevel 1 goto :erro
    goto :preparar
)

echo A obter o Python 3.14.11 x64 do NuGet para %BIN%...
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -Command ^
  "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue';" ^
  "$base=(Resolve-Path -LiteralPath $env:BIN).Path; $id=[guid]::NewGuid().ToString('N');" ^
  "$zip=Join-Path $base ($id+'.zip'); $stage=Join-Path $base $id;" ^
  "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12;" ^
  "try {" ^
  "Invoke-WebRequest -UseBasicParsing -TimeoutSec 120 -Uri 'https://api.nuget.org/v3-flatcontainer/python/3.14.11/python.3.14.11.nupkg' -OutFile $zip;" ^
  "$hash=[Security.Cryptography.SHA256]::Create().ComputeHash([IO.File]::ReadAllBytes($zip));" ^
  "if (([BitConverter]::ToString($hash) -replace '-','') -ne '8a4fa1ea5416120d30b6488ac4757cd0ccca3f132e3b7da22d696ccad30090ae') {throw 'SHA-256 do Python incorreto'};" ^
  "Add-Type -AssemblyName System.IO.Compression.FileSystem;" ^
  "[IO.Compression.ZipFile]::ExtractToDirectory($zip,$stage);" ^
  "[IO.Directory]::Move($stage,(Join-Path $base 'python-3.14.11'))" ^
  "} finally { [IO.File]::Delete($zip) }"
if errorlevel 1 goto :erro

:portatil
"%PORTABLE%" -I -B -m venv "%BIN%\ambiente"
if errorlevel 1 goto :erro

:preparar
"%PYTHON%" -I -B preparar.py
if errorlevel 1 goto :erro

:iniciar
if /i "%~1"=="--preparar" goto :fim
"%PYTHON%" -E -s -B editor_anexos_pdf.py %*
if errorlevel 1 goto :erro
:fim
popd
exit /b 0

:erro
echo.
echo Nao foi possivel iniciar. Confirme a ligacao a Internet na primeira
echo utilizacao e a permissao de escrita na pasta da aplicacao.
popd
if "%~1"=="" pause
exit /b 1
