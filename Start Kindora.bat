@echo off
REM ======================================================================
REM  Start Kindora on Windows. Double-click this file.
REM
REM  It starts the local app and opens http://localhost:8501 in your
REM  browser. Closing this black window stops Kindora.
REM
REM  This is the same job as "Start Kindora.command" on a Mac: use the
REM  project's own .venv when it exists, otherwise any Python 3 that is on
REM  PATH, and keep the window open if something goes wrong so the message
REM  can be read.
REM ======================================================================
setlocal enableextensions
title Kindora
cd /d "%~dp0"

REM ---- already running? then just open the page -----------------------
REM Opening a second copy would fail with "port already in use", which looks
REM like a crash. A tiny PowerShell check is the fastest way to ask Windows
REM whether something is listening on 8501.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$c=New-Object Net.Sockets.TcpClient; try{$c.Connect('127.0.0.1',8501);$c.Close();exit 0}catch{exit 1}" >nul 2>nul
if not errorlevel 1 (
  echo Kindora is already running. Opening http://localhost:8501
  start "" "http://localhost:8501"
  goto :done
)

REM ---- run the app ----------------------------------------------------
REM run_app.py looks for the project's .venv by itself, so even a plain
REM "python" that has no Streamlit still finds the right interpreter.
if exist ".venv\Scripts\python.exe" (
  echo Starting Kindora with the project environment...
  ".venv\Scripts\python.exe" run_app.py %*
  goto :check
)

where py >nul 2>nul
if not errorlevel 1 (
  echo Starting Kindora with Python...
  py -3 run_app.py %*
  goto :check
)

where python >nul 2>nul
if not errorlevel 1 (
  echo Starting Kindora with Python...
  python run_app.py %*
  goto :check
)

echo.
echo Kindora needs Python 3.10 or newer, and this computer does not have it.
echo.
echo   1. Install Python from https://www.python.org/downloads/
echo      On the first screen, tick "Add python.exe to PATH".
echo   2. Open a new Command Prompt in this folder and run:
echo.
echo        py -3 -m venv .venv
echo        .venv\Scripts\python -m pip install -r requirements.txt
echo.
echo   3. Double-click this file again.
echo.
goto :pause

:check
if errorlevel 1 goto :problem
goto :done

:problem
echo.
echo Something went wrong above. The first error line says why.
echo A common one: the environment is missing, so build it once with
echo   py -3 -m venv .venv
echo   .venv\Scripts\python -m pip install -r requirements.txt

:pause
echo.
pause
goto :eof

:done
REM The server keeps this window busy until it is closed on purpose, so there
REM is nothing to pause for on a normal exit.
endlocal
