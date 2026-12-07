@echo off
taskkill /FI "WINDOWTITLE eq Clipforge Backend*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Clipforge Frontend*" /T /F >nul 2>&1
echo Server Clipforge telah dihentikan.
timeout /t 2 >nul
