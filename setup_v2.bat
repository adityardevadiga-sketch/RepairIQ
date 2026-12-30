@echo off
cd /d "%~dp0"
echo RepairIQ v2 - first time setup. Your old project and database are not changed.
echo.
set "OLDENV=%~1"
if "%OLDENV%"=="" set "OLDENV=D:\RepairIQ\.env"
if not exist venv python -m venv venv || goto :fail
venv\Scripts\python -m pip install -q -r requirements.txt || goto :fail
venv\Scripts\python db\setup_v2.py --old-env "%OLDENV%" || goto :fail
venv\Scripts\python db\verify_consistency.py || goto :fail
cd frontend
call npm install || goto :fail
cd ..
echo.
echo Done. Now run start_all.bat and open http://localhost:5173
pause
exit /b 0
:fail
echo.
echo Setup stopped. Copy the text above and send it to Claude.
pause
exit /b 1
