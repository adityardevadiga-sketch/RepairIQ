@echo off
echo ============================================================
echo   RepairIQ — Starting MongoDB, FastAPI Backend & React UI
echo ============================================================

start "RepairIQ MongoDB (27017)" cmd /k call "%~dp0db\start_mongo.bat"
timeout /t 3 /nobreak >nul

start "RepairIQ FastAPI (8000)" cmd /k "cd /d %~dp0 && venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"
timeout /t 2 /nobreak >nul

start "RepairIQ React UI (5173)" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo Services launching:
echo   - MongoDB:   mongodb://127.0.0.1:27017  (DB: repairiq_v2, data: D:\repairiq_mongo_data)
echo   - API Docs:  http://localhost:8000/docs
echo   - Frontend:  http://localhost:5173
echo.
pause
