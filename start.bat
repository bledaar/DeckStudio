@echo off
REM Start Deck Studio vanuit Python (ontwikkelmodus).
REM De eerste keer installeert dit automatisch alles wat nodig is.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Eerste keer: virtuele omgeving maken...
    where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
    if not exist ".venv\Scripts\python.exe" (
        echo.
        echo Python is niet gevonden. Installeer Python 3.12 via python.org
        echo en vink "Add python.exe to PATH" aan.
        pause
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || (pause & exit /b 1)
)

if "%1"=="--debug" (
    ".venv\Scripts\python.exe" main.py --debug
) else (
    start "" ".venv\Scripts\pythonw.exe" main.py
)
