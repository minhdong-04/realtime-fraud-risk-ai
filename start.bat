@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"

set "MODE=%~1"
set "FLAG=%~2"
set "PY=%CD%\.venv\Scripts\python.exe"
set "BACK_LOG=%TEMP%\sentinelrisk_backend.log"
set "BACK_ERR=%TEMP%\sentinelrisk_backend.err.log"
set "FRONT_LOG=%TEMP%\sentinelrisk_frontend.log"
set "FRONT_ERR=%TEMP%\sentinelrisk_frontend.err.log"
set "BACK_PID_FILE=%TEMP%\sentinelrisk_back.pid"
set "FRONT_PID_FILE=%TEMP%\sentinelrisk_front.pid"

if not "%MODE%"=="" goto dispatch

:menu
cls
echo ============================================================
echo   SentinelRisk AI - Trinh khoi chay tu dong (Windows)
echo ============================================================
echo   [1] Chay Local (FastAPI + Next.js standalone)   [Mac dinh]
echo   [2] Chay Docker Compose (PostgreSQL + Redis + App)
echo   [3] Chay kiem thu tu dong (Ruff + PyTest + TypeScript)
echo   [0] Thoat
echo ============================================================
set "MODE=1"
set /p "MODE=Chon che do [1/2/3/0, nhan Enter = 1]: "

:dispatch
if "%MODE%"=="1" goto mode_local
if "%MODE%"=="2" goto mode_docker
if "%MODE%"=="3" goto mode_test
if "%MODE%"=="0" exit /b 0
echo [LOI] Lua chon khong hop le: %MODE%
if "%~1"=="" (
    pause
    goto menu
)
exit /b 1

:mode_local
echo.
echo [1/5] Kiem tra moi truong Python va Node.js...
call :ensure_python || goto fail_exit
call :ensure_node || goto fail_exit
call :ensure_venv || goto fail_exit

echo [2/5] Kiem tra tep .env va co so du lieu...
set "ENV_CREATED=0"
call :ensure_env || goto fail_exit
call :load_env
if "!ENV_CREATED!"=="1" (
    echo [INFO] Dong bo 3 tai khoan demo voi DEMO_PASSWORD trong .env...
    "%PY%" backend\scripts\seed_and_train.py || goto fail_exit
) else if not exist "fraud_platform.db" (
    echo [INFO] Khoi tao CSDL fraud_platform.db va du lieu mau...
    "%PY%" backend\scripts\seed_and_train.py || goto fail_exit
)

echo [3/5] Kiem tra Frontend Next.js standalone...
if not exist "frontend\node_modules" (
    echo [INFO] Cai dat frontend dependencies bang npm ci...
    pushd frontend
    call npm ci --no-audit --no-fund
    if errorlevel 1 (
        popd
        goto fail_exit
    )
    popd
)
if /i "%FLAG%"=="--rebuild" (
    echo [INFO] Build lai Next.js standalone production...
    pushd frontend
    call npm run build
    if errorlevel 1 (
        popd
        goto fail_exit
    )
    popd
) else if not exist "frontend\.next\standalone\server.js" (
    echo [INFO] Build Next.js standalone production...
    pushd frontend
    call npm run build
    if errorlevel 1 (
        popd
        goto fail_exit
    )
    popd
)
if exist "frontend\.next\static" (
    xcopy /E /I /Y "frontend\.next\static" "frontend\.next\standalone\.next\static" >nul
)

echo [4/5] Kiem tra cong mang 8000 va 3000...
call :check_port 8000 || goto fail_exit
call :check_port 3000 || goto fail_exit

echo [5/5] Khoi dong Backend (8000) va Frontend (3000)...
set "BACK_PID="
set "FRONT_PID="
del /q "%BACK_PID_FILE%" "%FRONT_PID_FILE%" >nul 2>&1
powershell -NoProfile -Command "$p = Start-Process -FilePath '%PY%' -ArgumentList '-m','uvicorn','backend.apps.api.main:app','--host','127.0.0.1','--port','8000' -WorkingDirectory '%CD%' -WindowStyle Hidden -RedirectStandardOutput '%BACK_LOG%' -RedirectStandardError '%BACK_ERR%' -PassThru; Set-Content -Path '%BACK_PID_FILE%' -Value $p.Id -NoNewline"
if exist "%BACK_PID_FILE%" set /p BACK_PID=<"%BACK_PID_FILE%"

set "PORT=3000"
set "HOSTNAME=127.0.0.1"
powershell -NoProfile -Command "$p = Start-Process -FilePath 'node' -ArgumentList 'server.js' -WorkingDirectory '%CD%\frontend\.next\standalone' -WindowStyle Hidden -RedirectStandardOutput '%FRONT_LOG%' -RedirectStandardError '%FRONT_ERR%' -PassThru; Set-Content -Path '%FRONT_PID_FILE%' -Value $p.Id -NoNewline"
if exist "%FRONT_PID_FILE%" set /p FRONT_PID=<"%FRONT_PID_FILE%"

if "%BACK_PID%"=="" (
    echo [LOI] Khong khoi dong duoc Backend.
    goto cleanup_local_fail
)
if "%FRONT_PID%"=="" (
    echo [LOI] Khong khoi dong duoc Frontend.
    goto cleanup_local_fail
)

echo [INFO] Dang doi he thong san sang (toi da 30 giay)...
powershell -NoProfile -Command "$ok=$false; for($i=0;$i -lt 30;$i++){ try{ $a=Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 'http://127.0.0.1:8000/health'; $b=Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 'http://127.0.0.1:3000/login'; if($a.StatusCode -eq 200 -and $b.StatusCode -eq 200){ $ok=$true; break } } catch {}; Start-Sleep -Seconds 1 }; if(-not $ok){ exit 1 }"
if errorlevel 1 (
    echo [LOI] Server khong phan hoi sau 30 giay. Xem log loi gan nhat:
    if exist "%BACK_ERR%" (
        echo --- Backend error log ---
        powershell -NoProfile -Command "Get-Content '%BACK_ERR%' -Tail 15"
    )
    if exist "%FRONT_ERR%" (
        echo --- Frontend error log ---
        powershell -NoProfile -Command "Get-Content '%FRONT_ERR%' -Tail 15"
    )
    goto cleanup_local_fail
)

echo.
echo ============================================================
echo   SentinelRisk AI da san sang!
echo ============================================================
echo   Giao dien web : http://localhost:3000/login
echo   API Swagger   : http://localhost:8000/docs
echo   Tai khoan     : analyst@fraud-platform.com
echo                   manager@fraud-platform.com
echo                   mlengineer@fraud-platform.com
if not "!DEMO_PASSWORD!"=="" echo   Mat khau      : !DEMO_PASSWORD!
echo   Log Backend   : %BACK_LOG%
echo   Log Frontend  : %FRONT_LOG%
echo   PID dang chay : Backend=%BACK_PID%, Frontend=%FRONT_PID%
echo ============================================================

if /i "%FLAG%"=="--smoke" (
    echo [OK] Smoke test local thanh cong - HTTP 200 cho ca Backend va Frontend.
    call :stop_local
    exit /b 0
)

start "" "http://localhost:3000/login"
echo.
echo Nhan phim bat ky trong cua so nay de DUNG ca 2 server va thoat...
pause >nul
call :stop_local
echo [OK] Da dung toan bo server an toan.
exit /b 0

:cleanup_local_fail
call :stop_local
goto fail_exit

:stop_local
if not "%BACK_PID%"=="" taskkill /PID %BACK_PID% /T /F >nul 2>&1
if not "%FRONT_PID%"=="" taskkill /PID %FRONT_PID% /T /F >nul 2>&1
exit /b 0

:mode_docker
echo.
echo [1/3] Kiem tra Docker Desktop...
where docker >nul 2>&1 || (echo [LOI] Chua cai dat Docker Desktop. & goto fail_exit)
docker info >nul 2>&1 || (echo [LOI] Docker Desktop dang tat. Hay mo Docker Desktop truoc khi chon [2]. & goto fail_exit)

echo [2/3] Kiem tra tep .env...
call :ensure_python || goto fail_exit
call :ensure_env || goto fail_exit

echo [3/3] Khoi dong Docker Compose (build + up -d)...
docker compose up -d --build || goto fail_exit
echo.
echo ============================================================
echo   Docker Compose da khoi chay thanh cong!
echo   Web UI : http://localhost:3000/login
echo   API    : http://localhost:8000/health
echo   Xem log: docker compose logs -f
echo   Tat app: docker compose down
echo ============================================================
if /i not "%FLAG%"=="--smoke" (
    start "" "http://localhost:3000/login"
    pause
)
exit /b 0

:mode_test
echo.
echo [1/3] Kiem tra moi truong kiem thu...
call :ensure_python || goto fail_exit
call :ensure_node || goto fail_exit
call :ensure_venv || goto fail_exit
"%PY%" -c "import pytest, ruff" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Cai dat cong cu kiem thu backend\requirements-test.txt...
    "%PY%" -m pip install -r backend\requirements-test.txt || goto fail_exit
)

echo [2/3] Chay Ruff Lint va PyTest (Unit, ML, Security, Integration, sentinelrisk-core, ^<300 dong/file)...
set "PYTHONPATH=%CD%\packages\sentinelrisk-core\src;%PYTHONPATH%"
"%PY%" -m ruff check --select E4,E7,E9,F backend tests scripts notebooks packages || goto fail_exit
"%PY%" -m pytest tests/ packages/sentinelrisk-core/tests -q || goto fail_exit

echo [3/3] Chay Frontend TypeScript check...
pushd frontend
call npx tsc --noEmit
if errorlevel 1 (
    popd
    goto fail_exit
)
popd

echo.
echo [OK] Tat ca cong kiem thu deu DAT!
if "%~1"=="" pause
exit /b 0

:ensure_python
where python >nul 2>&1 || (echo [LOI] Chua cai Python 3.12+ trong PATH. & exit /b 1)
exit /b 0

:ensure_node
where node >nul 2>&1 || (echo [LOI] Chua cai Node.js 20.9+ trong PATH. & exit /b 1)
exit /b 0

:ensure_venv
if not exist "%PY%" (
    echo [INFO] Tao moi truong ao .venv va cai dat thu vien backend...
    python -m venv .venv || exit /b 1
    "%PY%" -m pip install --upgrade pip || exit /b 1
    "%PY%" -m pip install -r backend\requirements.txt || exit /b 1
)
exit /b 0

:ensure_env
if exist ".env" exit /b 0
echo [INFO] Chua co tep .env — dang tu dong sinh secret cuc bo an toan...
set "GEN_PY=python"
if exist "%PY%" set "GEN_PY=%PY%"
"%GEN_PY%" -c "import secrets, pathlib; p=pathlib.Path('.env'); p.write_text('\n'.join(['APP_ENV=development', 'JWT_SECRET='+secrets.token_hex(32), 'INTERNAL_API_KEY='+secrets.token_hex(32), 'ALLOWED_ORIGINS=http://localhost:3000', 'BIND_HOST=127.0.0.1', 'DATABASE_URL=sqlite:///./fraud_platform.db', 'REDIS_HOST=localhost', 'REDIS_PORT=6379', 'REDIS_PASSWORD='+secrets.token_hex(16), 'KAFKA_BOOTSTRAP_SERVERS=localhost:9092', 'POSTGRES_PASSWORD='+secrets.token_hex(16), 'GRAFANA_ADMIN_PASSWORD='+secrets.token_hex(16), 'DEMO_PASSWORD=Sentinel-'+secrets.token_hex(4), 'NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1', 'NEXT_PUBLIC_DEMO_MODE=false'])+'\n', encoding='utf-8')" || exit /b 1
set "ENV_CREATED=1"
echo [OK] Da tao .env cuc bo (duoc .gitignore bao ve, khong commit len Git).
exit /b 0

:load_env
if not exist ".env" exit /b 0
for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
    set "K=%%A"
    if not "!K!"=="" if not "!K:~0,1!"=="#" (
        for /f "tokens=1 delims=#" %%V in ("%%B") do set "RAW_V=%%V"
        for /f "tokens=* delims= " %%T in ("!RAW_V!") do set "TRIM_V=%%T"
        for /l %%I in (1,1,8) do if "!TRIM_V:~-1!"==" " set "TRIM_V=!TRIM_V:~0,-1!"
        set "%%A=!TRIM_V!"
    )
)
exit /b 0

:check_port
set "BUSY_PID="
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":%~1 " ^| findstr "LISTENING"') do set "BUSY_PID=%%p"
if not "!BUSY_PID!"=="" (
    echo [LOI] Cong %~1 dang bi chiem boi PID !BUSY_PID!. Hay tat tien trinh do truoc khi chay lai.
    exit /b 1
)
exit /b 0

:fail_exit
echo.
echo [THAT BAI] Qua trinh khoi chay gap loi.
if "%~1"=="" pause
exit /b 1
