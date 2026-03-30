@echo off
echo ==============================================
echo SCHIAVO AUTOMATION - Iniciando Servidor
echo ==============================================
echo.
echo Abra o seu navegador e acesse: http://localhost:8000
echo.
echo Para fechar o servidor, feche esta janela preta.
echo ==============================================
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
