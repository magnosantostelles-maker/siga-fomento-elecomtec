@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ================================================
echo       SIGA FOMENTO - ELECOMTEC - v5.4.0
echo ================================================
where py >nul 2>nul
if errorlevel 1 (
  echo Python nao encontrado. Instale Python 3.10 ou superior em https://www.python.org/downloads/windows/
  echo Marque ADD PYTHON TO PATH durante a instalacao.
  pause
  exit /b 1
)
echo Verificando uma instancia anterior do SIGA na porta 5055...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$c=Get-NetTCPConnection -LocalPort 5055 -State Listen -ErrorAction SilentlyContinue; if($c){$ids=$c.OwningProcess | Select-Object -Unique; foreach($i in $ids){try{Stop-Process -Id $i -Force -ErrorAction Stop; Write-Host ('Instancia anterior encerrada: PID '+$i)}catch{}}}"
timeout /t 2 /nobreak >nul
py -m pip install -r requirements.txt
if errorlevel 1 (echo Falha ao instalar dependencias. Verifique a internet. & pause & exit /b 1)
start "" "http://127.0.0.1:5055/?versao=5.4.0"
echo Mantenha esta janela aberta enquanto utilizar o sistema.
py app.py
pause
