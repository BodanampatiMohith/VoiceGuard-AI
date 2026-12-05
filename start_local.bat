@echo off
echo ============================================
echo  VoiceGuard AI - Local Development Startup
echo ============================================

echo.
echo [1/5] Installing backend dependencies...
python -m pip install -r backend\requirements-local.txt --quiet

echo.
echo [2/5] Creating SQLite database tables...
set ENV_FILE=.env.local
python -I backend\scripts\init_db.py

echo.
echo [3/5] Seeding demo data (users, policies, calls)...
python -I backend\scripts\seed_data.py

echo.
echo [4/5] Processing pending audit jobs...
python -I backend\scripts\process_pending.py

echo.
echo [5/5] Starting backend server on http://localhost:8001 ...
start "VoiceGuard Backend" cmd /k "set ENV_FILE=.env.local && python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload --app-dir backend"

echo.
echo Installing frontend dependencies (first run only)...
cd frontend
call npm install --silent
echo.
echo Starting frontend on http://localhost:3000 ...
start "VoiceGuard Frontend" cmd /k "npm run dev"
cd ..

echo.
echo ============================================
echo  VoiceGuard is starting up!
echo.
echo  Backend API:  http://localhost:8001
echo  API Docs:     http://localhost:8001/docs
echo  Frontend UI:  http://localhost:3000
echo.
echo  Demo users:
echo    admin@voiceguard.demo / Admin@12345
echo    analyst@voiceguard.demo / Analyst@12345
echo    viewer@voiceguard.demo / Viewer@12345
echo ============================================
