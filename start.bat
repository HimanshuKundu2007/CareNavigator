@echo off
title CareNavigator Launcher
echo ============================================
echo  CareNavigator - Smarter Follow-ups. Better Care.
echo ============================================
echo Starting FastAPI Backend on http://localhost:8000 ...
start "CareNavigator Backend" cmd /k "cd /d %~dp0backend && venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000"

timeout /t 2 /nobreak >nul

echo Starting React Frontend on http://localhost:5173 ...
start "CareNavigator Frontend" cmd /k "cd /d %~dp0frontend && npm.cmd run dev"

echo.
echo Both servers are launching in separate windows:
echo  - Frontend: http://localhost:5173
echo  - Backend API: http://localhost:8000
echo  - API Docs: http://localhost:8000/docs
echo.
pause

