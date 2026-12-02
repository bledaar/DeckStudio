@echo off
REM Bouwt Deck Studio tot een echte app (.exe) en zet een snelkoppeling op je bureaublad.
REM Meestal niet nodig: aanpassingen aan de code werken meteen (live updates).
REM Sluit Deck Studio eerst af, anders kan de .exe niet vervangen worden.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Start eerst een keer start.bat, dan wordt alles geinstalleerd.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -m pip install pyinstaller || (pause & exit /b 1)
".venv\Scripts\python.exe" tools\build.py || (pause & exit /b 1)

echo.
echo Snelkoppeling op je bureaublad maken...
"dist\DeckStudio\DeckStudio.exe" --maak-snelkoppeling

echo.
echo Klaar! De app staat in: %~dp0dist\DeckStudio\DeckStudio.exe
echo Er staat nu een snelkoppeling op je bureaublad.
pause
