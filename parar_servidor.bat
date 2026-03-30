@echo off
setlocal
cd /d "%~dp0"

:: Porta padrao
set PORT=8000

:: Tenta ler do .env se existir
if exist .env (
    for /f "tokens=2 delims==" %%a in ('findstr /I "APP_PORT" .env') do (
        set PORT=%%a
    )
)

:: Limpa espaços em branco
set PORT=%PORT: =%

echo ==============================================
echo PARANDO SERVIDOR NA PORTA: %PORT%
echo ==============================================

:: 1. Tenta encerramento amigavel via API (com o novo endpoint que adicionamos)
echo Solicitando encerramento...
curl -s -m 2 -X POST http://localhost:%PORT%/api/shutdown >nul 2>&1

:: 2. Aguarda um momento (ping serve como delay robusto)
ping 127.0.0.1 -n 3 >nul

:: 3. Verifica se ainda existe algo ouvindo nessa porta e mata o processo
for /f "tokens=5" %%a in ('netstat -aon ^| findstr /C:":%PORT% " ^| findstr LISTENING') do (
    echo Encontrado processo %%a na porta %PORT%. Finalizando...
    taskkill /F /PID %%a /T >nul 2>&1
)

echo.
echo Servidor na porta %PORT% foi processado.
timeout /t 3 >nul 2>&1
exit
