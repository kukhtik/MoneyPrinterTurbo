@echo off
REM Double-click launcher: runs the WSL autostart script (tunnel + WebUI).
wsl.exe bash -lc "cd /home/kukhtik/MoneyPrinterTurbo && ./run.sh"
pause
