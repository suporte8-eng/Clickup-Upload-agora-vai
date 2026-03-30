@echo off
cd /d "%~dp0"
echo Iniciando Servidor em Segundo Plano...
start "" wscript.exe "iniciar_invisivel.vbs"
timeout /t 2 >nul
exit
