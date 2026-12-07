@echo off
title Clipforge Launcher
echo Menyalakan engine Clipforge...

netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul
if errorlevel 1 (
    start "Clipforge Backend" /min cmd /k "cd /d D:\CLIP\backend && D:\CLIP\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000"
)

netstat -ano | findstr ":3000 " | findstr "LISTENING" >nul
if errorlevel 1 (
    start "Clipforge Frontend" /min cmd /k "cd /d D:\CLIP && npx next dev -H 0.0.0.0 -p 3000"
)

powershell -NoProfile -Command "for($i=0;$i -lt 30;$i++){try{$r=Invoke-WebRequest -UseBasicParsing http://localhost:3000 -TimeoutSec 1;if($r.StatusCode -eq 200){break}}catch{Start-Sleep -Milliseconds 500}}"
start "" "http://localhost:3000"
exit
