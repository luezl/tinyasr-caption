@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title tinyasr-caption deploy

set "RAW_TINYASR=https://raw.githubusercontent.com/dkaraush/tinyasr/main/models"
set "RAW_VENDOR=https://raw.githubusercontent.com/luezl/tinyasr-caption/main/vendor"
set "LLAMA_URL=https://github.com/ggml-org/llama.cpp/releases/download/b13844/llama-b13844-bin-win-cpu-x64.zip"
set "PLAMO_HF=https://huggingface.co/pfnet/plamo-3-translate-0.8b-GGUF/resolve/main/plamo-3-translate-0.8b-Q4_K_M.gguf"
set "PLAMO_MIRROR=https://hf-mirror.com/pfnet/plamo-3-translate-0.8b-GGUF/resolve/main/plamo-3-translate-0.8b-Q4_K_M.gguf"
set "MODELS=%~dp0models"
set "PY=runtime\venv\Scripts\python.exe"
set "PLAMO=%MODELS%\plamo-0.8b\plamo-3-translate-0.8b-Q4_K_M.gguf"

echo ============================================
echo   tinyasr-caption - one-click deploy
echo   creates runtime\ and models\ in this folder
echo ============================================
echo.

where uv >nul 2>nul
if errorlevel 1 (
  echo [ERROR] uv not found. Install it first: https://docs.astral.sh/uv/getting-started/installation/
  echo         Then run this script again.
  pause
  exit /b 1
)
where curl.exe >nul 2>nul
if errorlevel 1 (
  echo [ERROR] curl.exe not found ^(built into Windows 10 1803+^).
  pause
  exit /b 1
)

rem ---------- 1. Python runtime ----------
if exist "%PY%" goto :runtime_ok
echo [1/4] preparing Python runtime in runtime\ ...
if exist "runtime\python\python.exe" goto :pydir_ok
uv python install 3.12
for /f "usebackq delims=" %%I in (`uv python find 3.12`) do call :copy_python "%%I"
:pydir_ok
if not exist "runtime\python\python.exe" (
  echo [ERROR] could not prepare standalone Python. Check: uv python install 3.12
  pause
  exit /b 1
)
uv venv runtime\venv --python runtime\python\python.exe
uv pip install --python "%PY%" PySide6-Essentials ctranslate2 sentencepiece numpy soundcard
if not exist "%PY%" (
  echo [ERROR] failed to create the runtime venv.
  pause
  exit /b 1
)
:runtime_ok
echo [1/4] Python runtime OK

rem ---------- 2. ASR files ----------
if not exist "%MODELS%" mkdir "%MODELS%"
if exist "%MODELS%\tinyasr.dll" if exist "%MODELS%\ja.tzf" if exist "%MODELS%\zh.tzf" if exist "%MODELS%\silero_vad.onnx" goto :models_ok
echo [2/4] downloading ASR files ^(tinyasr.dll + ja/zh/VAD models^) ...
if not exist "%MODELS%\tinyasr.dll" call :download "%RAW_VENDOR%/tinyasr.dll" "%MODELS%\tinyasr.dll"
for %%F in (ja.tzf zh.tzf silero_vad.onnx) do (
  if not exist "%MODELS%\%%F" (
    call :download "%RAW_TINYASR%/%%F.gz" "%MODELS%\%%F.gz"
    if exist "%MODELS%\%%F.gz" call :gunzip "%MODELS%\%%F.gz" "%MODELS%\%%F"
    if exist "%MODELS%\%%F.gz" del /q "%MODELS%\%%F.gz"
  )
)
if not exist "%MODELS%\ja.tzf" (
  echo [ERROR] failed to download ASR models. Check the network and run this script again.
  pause
  exit /b 1
)
:models_ok
echo [2/4] ASR files OK

rem ---------- 3. translation model (PLaMo 3 Translate 0.8B + llama.cpp) ----------
if exist "%PLAMO%" if exist "runtime\llama\llama-server.exe" goto :mt_ok
echo [3/4] downloading llama.cpp + PLaMo 3 Translate 0.8B ^(~600 MB^) ...
if not exist "runtime\llama\llama-server.exe" (
  call :download "%LLAMA_URL%" "runtime\llama.zip"
  if exist "runtime\llama.zip" powershell -NoProfile -Command "Expand-Archive -Force -Path 'runtime\llama.zip' -DestinationPath 'runtime\llama'"
  if exist "runtime\llama.zip" del /q "runtime\llama.zip"
)
if not exist "%MODELS%\plamo-0.8b" mkdir "%MODELS%\plamo-0.8b"
if not exist "%PLAMO%" call :download2 "%PLAMO_HF%" "%PLAMO_MIRROR%" "%PLAMO%"
if not exist "runtime\llama\llama-server.exe" (
  echo [ERROR] failed to download llama.cpp. Check the network and run this script again.
  pause
  exit /b 1
)
if not exist "%PLAMO%" (
  echo [ERROR] failed to download the PLaMo translation model. Check the network and run this script again.
  pause
  exit /b 1
)
:mt_ok
echo [3/4] translation model OK

rem ---------- 4. verify ----------
echo [4/4] verifying runtime ...
"%PY%" -c "import PySide6, ctranslate2, sentencepiece, numpy, soundcard; print('dependencies OK')"
if errorlevel 1 (
  echo [ERROR] runtime check failed. Delete runtime\venv and run this script again.
  pause
  exit /b 1
)

echo.
echo Deploy finished. Double-click start_subtitles.bat to run.
echo Quick test:  %PY% -m app.main --demo --seconds 20
echo.
pause
exit /b 0

rem ---------- helpers ----------
:copy_python
if exist "runtime\python\python.exe" exit /b 0
for %%I in ("%~1") do set "PYDIR=%%~dpI"
echo      copying standalone Python from %PYDIR%
robocopy "%PYDIR%." "runtime\python" /E /MT:8 /NFL /NDL /NJH /NJS /NP >nul
exit /b 0

:download
set /a DL_TRY=0
:dl_loop
set /a DL_TRY+=1
curl.exe -fL -C - --retry 3 --retry-delay 2 --connect-timeout 20 -o "%~2" "%~1" >nul 2>&1
if not errorlevel 1 exit /b 0
if %DL_TRY% GEQ 6 exit /b 1
timeout /t 2 /nobreak >nul 2>&1
goto :dl_loop

:download2
set /a DL_TRY=0
:dl2_loop
set /a DL_TRY+=1
curl.exe -fL -C - --retry 3 --retry-delay 2 --connect-timeout 20 -o "%~3" "%~1" >nul 2>&1
if not errorlevel 1 exit /b 0
curl.exe -fL -C - --retry 3 --retry-delay 2 --connect-timeout 20 -o "%~3" "%~2" >nul 2>&1
if not errorlevel 1 exit /b 0
if %DL_TRY% GEQ 12 exit /b 1
timeout /t 3 /nobreak >nul 2>&1
goto :dl2_loop

:gunzip
"%PY%" -c "import gzip,shutil,sys; shutil.copyfileobj(gzip.open(sys.argv[1],'rb'), open(sys.argv[2],'wb'))" "%~1" "%~2"
exit /b 0
