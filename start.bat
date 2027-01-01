@echo off
setlocal EnableExtensions DisableDelayedExpansion

REM ============================================================
REM  GUIDE SCOLAIRE - LANCEMENT LOCAL WINDOWS
REM  Ollama + IA service + Backend API + Worker video + Flutter
REM ============================================================

for %%I in ("%~dp0.") do set "PROJECT_ROOT=%%~fI"
set "BACKEND_DIR=%PROJECT_ROOT%\backend"
set "IA_DIR=%PROJECT_ROOT%\ia-service"
set "FRONTEND_DIR=%PROJECT_ROOT%\frontend"
set "LOGS_DIR=%PROJECT_ROOT%\scripts\logs"

set "BACKEND_PORT=8000"
set "IA_PORT=8002"
set "FRONTEND_PORT=3000"
set "BROWSER=chrome"

title Guide Scolaire - Lanceur local

echo.
echo ============================================================
echo   GUIDE SCOLAIRE - LANCEMENT LOCAL
echo ============================================================
echo.

REM ------------------------- Preconditions -------------------------
where python >NUL 2>&1
if errorlevel 1 (
    echo [ERREUR] Python est introuvable dans le PATH.
    goto :fail
)
where flutter >NUL 2>&1
if errorlevel 1 (
    echo [ERREUR] Flutter est introuvable dans le PATH.
    goto :fail
)
where ollama >NUL 2>&1
if errorlevel 1 (
    echo [ERREUR] Ollama est introuvable dans le PATH.
    goto :fail
)

if not exist "%BACKEND_DIR%\.env\Scripts\activate.bat" (
    echo [ERREUR] Environnement Python du backend introuvable :
    echo          %BACKEND_DIR%\.env\Scripts\activate.bat
    goto :fail
)
if not exist "%IA_DIR%\.env\Scripts\activate.bat" (
    echo [ERREUR] Environnement Python du service IA introuvable :
    echo          %IA_DIR%\.env\Scripts\activate.bat
    goto :fail
)
if not exist "%FRONTEND_DIR%\pubspec.yaml" (
    echo [ERREUR] Projet Flutter introuvable : %FRONTEND_DIR%
    goto :fail
)

if not exist "%LOGS_DIR%" mkdir "%LOGS_DIR%"

REM The backend and IA renderer must receive the same internal service token.
if not defined IA_SERVICE_INTERNAL_TOKEN (
    for /f "delims=" %%A in ('powershell -NoProfile -Command "$bytes=New-Object byte[] 32; $rng=[Security.Cryptography.RandomNumberGenerator]::Create(); $rng.GetBytes($bytes); $rng.Dispose(); [Convert]::ToBase64String($bytes)"') do set "IA_SERVICE_INTERNAL_TOKEN=%%A"
)
if not defined IA_SERVICE_INTERNAL_TOKEN (
    echo [ERREUR] Impossible de generer le jeton interne IA.
    goto :fail
)

REM ------------------------- Ollama -------------------------
echo [INFO] Verification d'Ollama...
tasklist /FI "IMAGENAME eq ollama.exe" 2>NUL | find /I "ollama.exe" >NUL
if errorlevel 1 (
    echo [INFO] Demarrage d'Ollama...
    start "Ollama" /D "%PROJECT_ROOT%" cmd /k "ollama serve"
) else (
    echo [OK] Ollama est deja actif.
)

REM ------------------------- IA service -------------------------
echo [INFO] Demarrage du service IA sur le port %IA_PORT%...
start "Guide Scolaire - IA" /D "%IA_DIR%" cmd /k "call .env\Scripts\activate.bat && set OLLAMA_BASE_URL=http://127.0.0.1:11434 && uvicorn src.main:app --host 127.0.0.1 --port %IA_PORT%"

REM ------------------------- Database migrations -------------------------
echo [INFO] Application des migrations de base de donnees...
pushd "%BACKEND_DIR%"
call .env\Scripts\activate.bat
python -m alembic upgrade head
if errorlevel 1 (
    echo [ERREUR] Les migrations de base de donnees ont echoue.
    popd
    goto :fail
)
popd

REM ------------------------- Backend API + durable video worker -------------------------
echo [INFO] Demarrage du backend API et de son worker video sur le port %BACKEND_PORT%...
start "Guide Scolaire - API" /D "%BACKEND_DIR%" cmd /k "call .env\Scripts\activate.bat && set IA_SERVICE_URL=http://127.0.0.1:%IA_PORT% && uvicorn app.main:app --host 127.0.0.1 --port %BACKEND_PORT%"

REM ------------------------- Flutter -------------------------
echo [INFO] Demarrage de Flutter Web sur le port %FRONTEND_PORT%...
start "Guide Scolaire - Flutter" /D "%FRONTEND_DIR%" cmd /k "flutter run -d %BROWSER% --web-port %FRONTEND_PORT%"

echo.
echo ============================================================
echo   Services lances
echo ============================================================
echo   Frontend        : http://localhost:%FRONTEND_PORT%
echo   Backend API     : http://localhost:%BACKEND_PORT%
echo   Backend health  : http://localhost:%BACKEND_PORT%/health
echo   IA service      : http://localhost:%IA_PORT%
echo   IA health       : http://localhost:%IA_PORT%/health
echo   Ollama          : http://127.0.0.1:11434
echo   Worker video    : integre au backend (file durable en base)
echo.
echo   Quatre fenetres de service sont ouvertes.
echo   Pour tout arreter, ferme les fenetres de service.
echo ============================================================
echo.

exit /b 0

:fail
echo.
echo Le lancement a ete interrompu. Corrige le pre-requis indique ci-dessus.
pause
exit /b 1
