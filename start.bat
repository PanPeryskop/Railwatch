@echo off
cd /d "%~dp0"

start "Railwatch backend" cmd /k "cd backend && uv run railwatch serve --reload"
start "Railwatch frontend" cmd /k "cd frontend\railwatch && npm run dev"
