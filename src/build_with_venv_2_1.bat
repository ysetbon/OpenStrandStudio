@echo off
REM ============================================================================
REM  OpenStrand Studio 2.1 - one-command Windows build (smallest exe)
REM
REM  Does everything in one run:
REM    1. Makes a fresh virtual environment (build_env_2_1) and installs ONLY
REM       what the app needs: PyQt5, numpy, the agent's packages and PyInstaller
REM       (requirements_build_2_1.txt). Nothing else on the computer ends up
REM       inside the exe, so it stays as small as it can be.
REM    2. Builds dist\OpenStrandStudio.exe from OpenStrandStudio.spec, and
REM       dist\agent_data (the agent's data, installed beside the exe).
REM    3. If Inno Setup 6 is installed, compiles the installer
REM       dist\OpenStrandStudioSetup_<date>_2_1.exe from
REM       "inno setup\OpenStrand Studio2_1.iss".
REM
REM  Usage (Command Prompt or PowerShell), from the src folder:
REM    build_with_venv_2_1.bat
REM
REM  Optional: choose the Python to build with (3.9 - 3.13; 3.14 is not
REM  supported by PyQt5):
REM    set PYTHON=C:\Python313\python.exe
REM    build_with_venv_2_1.bat
REM ============================================================================
setlocal EnableExtensions

REM Always run from this script's folder (src), wherever it was started from.
cd /d "%~dp0"

set "VENV=build_env_2_1"
set "SPEC=OpenStrandStudio.spec"
set "ISS=inno setup\OpenStrand Studio2_1.iss"

echo ==================================================
echo  OpenStrand Studio - Windows build  (v2.1)
echo ==================================================

REM --- Pick a Python: %PYTHON%, else the newest supported one the py launcher has.
set "PY="
if defined PYTHON set "PY="%PYTHON%""
if defined PY goto :check_python
for %%V in (3.13 3.12 3.11 3.10) do (
    if not defined PY (
        py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V"
    )
)
if not defined PY set "PY=python"

:check_python
%PY% -c "import sys; sys.exit(0 if (3, 9) <= sys.version_info[:2] < (3, 14) else 1)" >nul 2>&1
if errorlevel 1 (
    echo.
    echo ERROR: no supported Python found. OpenStrand Studio builds with Python 3.9 - 3.13
    echo        ^(PyQt5 does not work with 3.14^). Install Python 3.13 from python.org,
    echo        or point PYTHON at one:  set PYTHON=C:\path\to\python.exe
    goto :fail
)
echo  Python: %PY%
%PY% --version
echo.

REM --- Step 1: a clean virtual environment with only what the app needs -------
echo [1/3] Creating a clean virtual environment (%VENV%)...
%PY% -m venv --clear "%VENV%"
if errorlevel 1 goto :fail
set "VPY=%CD%\%VENV%\Scripts\python.exe"

"%VPY%" -m pip install --upgrade pip --quiet
"%VPY%" -m pip install -r requirements_build_2_1.txt
if errorlevel 1 goto :fail

REM --- Step 2: the exe --------------------------------------------------------
echo.
echo [2/3] Building dist\OpenStrandStudio.exe with PyInstaller...
rmdir /s /q build 2>nul
del /q "dist\OpenStrandStudio.exe" 2>nul
"%VPY%" -m PyInstaller "%SPEC%" --noconfirm --clean
if errorlevel 1 goto :fail
if not exist "dist\OpenStrandStudio.exe" (
    echo ERROR: dist\OpenStrandStudio.exe was not produced.
    goto :fail
)
if not exist "dist\agent_data\craft_library\catalog.json" (
    echo ERROR: dist\agent_data, the agent's data, was not produced.
    goto :fail
)
for %%F in ("dist\OpenStrandStudio.exe") do set /a EXE_MB=%%~zF / 1048576
echo  dist\OpenStrandStudio.exe: %EXE_MB% MB

REM --- Step 3: the installer (Inno Setup 6) -----------------------------------
echo.
echo [3/3] Compiling the installer...
set "ISCC="
for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%I"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
    echo  Inno Setup 6 was not found, so only the exe was built.
    echo  Install it from https://jrsoftware.org/isdl.php and run this script again,
    echo  or open "%ISS%" in Inno Setup and press Compile.
    goto :done
)
"%ISCC%" "%ISS%"
if errorlevel 1 goto :fail
for %%F in ("dist\OpenStrandStudioSetup_*_2_1.exe") do echo  dist\%%~nxF: %%~zF bytes

:done
echo.
echo ==================================================
echo  Done. Output is in: %CD%\dist
echo ==================================================
endlocal
pause
exit /b 0

:fail
echo.
echo Build FAILED - see the messages above.
endlocal
pause
exit /b 1
