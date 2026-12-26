@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not defined LLAMA_SERVER (
    set "LLAMA_SERVER=llama-server.exe"
    if exist ".bin\b13638\llama-server.exe" set "LLAMA_SERVER=.bin\b13638\llama-server.exe"
)
if not defined PORT set "PORT=9931"
if not defined CTX set "CTX=262144"

"%LLAMA_SERVER%" --models-preset glimmer.ini --no-models-autoload --host 127.0.0.1 --port "%PORT%" -ngl 99 -np 1 -c "%CTX%"
if errorlevel 1 (
    echo Glimmer failed to start. Check llama-server, the cached model and port %PORT%.
    pause
    exit /b 1
)
