@echo off
rem Cursor Bite - build the Windows installer.
rem   1. creates a clean build venv (.build-venv) with only this project's dependencies
rem   2. builds dist\CursorBite\ with PyInstaller
rem   3. compiles installer\cursor_bite.iss with Inno Setup 6
rem Run from anywhere; output: installer\Output\CursorBite-Setup-<version>.exe
setlocal
cd /d "%~dp0.."

where py >nul 2>&1 && (set "PY=py -3") || (set "PY=python")

if not exist ".build-venv\Scripts\python.exe" (
  echo [1/3] Creating a clean build environment...
  %PY% -m venv .build-venv || goto :fail
)
call ".build-venv\Scripts\activate.bat" || goto :fail
python -m pip install --quiet --upgrade pip || goto :fail
python -m pip install --quiet -r requirements.txt pyinstaller || goto :fail

echo [2/3] Building dist\CursorBite with PyInstaller...
pyinstaller --noconfirm --clean cursor_bite.spec || goto :fail

set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
  echo.
  echo Inno Setup 6 is not installed. Install it once with:
  echo   winget install --id JRSoftware.InnoSetup -e
  echo then run this script again. The EXE build is ready in dist\CursorBite\.
  goto :fail
)

echo [3/3] Compiling the installer...
"%ISCC%" installer\cursor_bite.iss || goto :fail

echo.
echo Done: installer\Output\
dir /b installer\Output\*.exe
exit /b 0

:fail
echo.
echo Build failed - see the messages above.
exit /b 1
