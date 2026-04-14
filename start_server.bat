@echo off
echo ============================================
echo  AGRI PROFESSOR - Starting Server + Tunnel
echo ============================================

:: Activate conda and start Flask server
start "AGRI-PROFESSOR-SERVER" cmd /k "conda activate master_gpu && set KB_PATH=crop_ai/knowledge/knowledge_base.json && set OLLAMA_URL=http://localhost:11434/api/generate && set MODEL_NAME=cropai-rurtech && cd /d E:\FAO Data && python crop_ai_docker/app/server.py"

:: Wait for server to start
timeout /t 5 /nobreak

:: Start Cloudflare tunnel
start "AGRI-PROFESSOR-TUNNEL" cmd /k "cloudflared tunnel --url http://localhost:5000"

echo.
echo Server starting on http://localhost:5000
echo Cloudflare tunnel will show public URL in the tunnel window
echo.
pause
