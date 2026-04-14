@echo off
echo ============================================================
echo   CROP AI by RurTech (Aryans LLP)
echo   Voice + Multilingual Farming Assistant
echo ============================================================
echo.
echo [1/3] Checking Ollama...
ollama list 2>nul | findstr "cropai-rurtech" >nul
if errorlevel 1 (
    echo ERROR: cropai-rurtech model not found in Ollama!
    echo Run: ollama create cropai-rurtech -f crop_ai\Modelfile
    pause
    exit /b 1
)
echo OK - cropai-rurtech model found
echo.
echo [2/3] Starting CROP AI server on port 5000...
start "CROP AI Server" cmd /c "conda activate master_gpu && cd /d %~dp0 && python app\server.py"
timeout /t 5 >nul
echo.
echo [3/3] Starting Cloudflare Tunnel...
echo Your CROP AI will be available at a public URL below:
echo.
cloudflared tunnel --url http://localhost:5000
