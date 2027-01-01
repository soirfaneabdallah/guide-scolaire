@echo off
REM ============================================================
REM  start.bat
REM  Lance tous les serveurs E-learningAI en local (Windows)
REM  + ouvre automatiquement Chrome sur l'app
REM ============================================================

setlocal EnableDelayedExpansion

REM ------------------------------------------------------------
REM  CONFIGURATION
REM ------------------------------------------------------------
set "PROJECT_ROOT=%~dp0"
set "PROJECT_ROOT=%PROJECT_ROOT:~0,-1%"

set "BACKEND_DIR=%PROJECT_ROOT%\backend"
set "IA_DIR=%PROJECT_ROOT%\ia-service"
set "FRONTEND_DIR=%PROJECT_ROOT%\frontend"
set "LOGS_DIR=%PROJECT_ROOT%\scripts\logs"

set "BACKEND_PORT=8000"
set "IA_PORT=8002"
set "FRONTEND_PORT=3000"

REM Jeton temporaire cryptographiquement aleatoire, partage par les processus
REM backend et ia-service enfants. Ne jamais inscrire de valeur fixe dans Git.
REM En production, fournir le meme secret aleatoire via l'environnement des deux services.
if not defined IA_SERVICE_INTERNAL_TOKEN (
    for /f "delims=" %%A in ('powershell -NoProfile -Command "$bytes=New-Object byte[] 32; $rng=[Security.Cryptography.RandomNumberGenerator]::Create(); $rng.GetBytes($bytes); $rng.Dispose(); [Convert]::ToBase64String($bytes)"') do set "IA_SERVICE_INTERNAL_TOKEN=%%A"
)
if not defined IA_SERVICE_INTERNAL_TOKEN (
    echo [ERREUR] Impossible de generer le jeton interne IA.
    pause
    exit /b 1
)

REM 👉 Navigateur cible : chrome, edge, firefox
set "BROWSER=chrome"

REM ------------------------------------------------------------
REM  PRÉPARATION
REM ------------------------------------------------------------
if not exist "%LOGS_DIR%" mkdir "%LOGS_DIR%"

title E-learningAI - Lanceur

echo.
echo ============================================================
echo   E-learningAI - Lancement local
echo ============================================================
echo.

REM ------------------------------------------------------------
REM  VÉRIFICATIONS
REM ------------------------------------------------------------
where ollama >NUL 2>&1
if errorlevel 1 (
    echo [ERREUR] Ollama n'est pas installe ou pas dans le PATH.
    pause
    exit /b 1
)

where flutter >NUL 2>&1
if errorlevel 1 (
    echo [ERREUR] Flutter n'est pas installe ou pas dans le PATH.
    pause
    exit /b 1
)

where python >NUL 2>&1
if errorlevel 1 (
    echo [ERREUR] Python n'est pas installe ou pas dans le PATH.
    pause
    exit /b 1
)

REM ------------------------------------------------------------
REM  1. OLLAMA
REM ------------------------------------------------------------
echo [INFO] Verification d'Ollama...
tasklist /FI "IMAGENAME eq ollama.exe" 2>NUL | find /I "ollama.exe" >NUL
if errorlevel 1 (
    echo [INFO] Demarrage d'Ollama...
    start "Ollama" /MIN cmd /c "ollama serve > "%LOGS_DIR%\ollama.log" 2>&1"
    timeout /t 3 /nobreak >NUL
    echo [OK] Ollama demarre
) else (
    echo [OK] Ollama tourne deja
)

REM ------------------------------------------------------------
REM  2. IA-SERVICE
REM ------------------------------------------------------------
echo [INFO] Demarrage du ia-service (port %IA_PORT%)...
start "ia-service" cmd /k "cd /D "%IA_DIR%" && call .env\Scripts\activate.bat && uvicorn src.main:app --reload --port %IA_PORT%"
echo [OK] ia-service lance

REM ------------------------------------------------------------
REM  3. BACKEND
REM ------------------------------------------------------------
echo [INFO] Demarrage du backend (port %BACKEND_PORT%)...
start "backend" cmd /k "cd /D "%BACKEND_DIR%" && call .env\Scripts\activate.bat && uvicorn app.main:app --reload --port %BACKEND_PORT%"
echo [OK] Backend lance

REM ------------------------------------------------------------
REM  4. FRONTEND (avec navigateur précisé)
REM ------------------------------------------------------------
echo [INFO] Demarrage du frontend Flutter (port %FRONTEND_PORT%, navigateur: %BROWSER%)...
start "frontend" cmd /k "cd /D "%FRONTEND_DIR%" && flutter run -d %BROWSER% --web-port %FRONTEND_PORT%"
echo [OK] Frontend lance

REM ------------------------------------------------------------
REM  OUVERTURE AUTO DU NAVIGATEUR (en secours)
REM ------------------------------------------------------------
REM  Si Flutter n'ouvre pas le navigateur, on le fait nous-mêmes
REM  après un délai (le temps que Flutter compile).
echo [INFO] Ouverture du navigateur dans 15s...
start "" /B cmd /c "timeout /t 15 /nobreak >NUL && start http://localhost:%FRONTEND_PORT%"

REM ------------------------------------------------------------
REM  RÉCAPITULATIF
REM ------------------------------------------------------------
echo.
echo ============================================================
echo   Tous les serveurs sont lances
echo ============================================================
echo.
echo   Frontend        : http://localhost:%FRONTEND_PORT%
echo   Backend API     : http://localhost:%BACKEND_PORT%
echo   Backend docs    : http://localhost:%BACKEND_PORT%/docs
echo   ia-service      : http://localhost:%IA_PORT%
echo   ia-service docs : http://localhost:%IA_PORT%/docs
echo   Ollama          : http://localhost:11434
echo.
echo   Navigateur : %BROWSER%
echo.
echo   Logs : %LOGS_DIR%
echo.
echo   Pour tout arreter, ferme les 3 fenetres ouvertes.
echo ============================================================
echo.

timeout /t 5 /nobreak >NUL
exit /b 0