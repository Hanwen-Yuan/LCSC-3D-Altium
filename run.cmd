@echo off
setlocal
set "BASE=%LOCALAPPDATA%\LCSC2AD"
set "INSTALL=%BASE%\App"
set "LOG=%BASE%\launch.log"
if not exist "%BASE%" mkdir "%BASE%"
if not exist "%INSTALL%" mkdir "%INSTALL%"
echo launch cwd=%CD% > "%LOG%"
copy /y "%~dp0runtime.zip" "%INSTALL%\runtime.zip" >nul
copy /y "%~dp0web.zip" "%INSTALL%\web.zip" >nul
copy /y "%~dp0app.py" "%INSTALL%\app.py" >nul
copy /y "%~dp0npnp.exe" "%INSTALL%\npnp.exe" >nul
copy /y "%~dp0npnp-LICENSE.txt" "%INSTALL%\npnp-LICENSE.txt" >nul
copy /y "%~dp0LICENSE" "%INSTALL%\LICENSE" >nul
copy /y "%~dp0THIRD_PARTY_NOTICES.md" "%INSTALL%\THIRD_PARTY_NOTICES.md" >nul
copy /y "%~dp0OCCT_LGPL_EXCEPTION.txt" "%INSTALL%\OCCT_LGPL_EXCEPTION.txt" >nul
pushd "%INSTALL%"
if not exist runtime\pythonw.exe (
    echo extracting runtime >> "%LOG%"
    mkdir runtime 2>nul
    tar -xf runtime.zip -C runtime >> "%LOG%" 2>&1
    if errorlevel 1 exit /b 11
)
echo extracting web >> "%LOG%"
mkdir web 2>nul
tar -xf web.zip -C web >> "%LOG%" 2>&1
if errorlevel 1 exit /b 12
if not exist npnp.exe exit /b 13
echo starting installed app >> "%LOG%"
start "LCSC 3D & Altium" /D "%INSTALL%" "%INSTALL%\runtime\pythonw.exe" "%INSTALL%\app.py"
popd
endlocal & exit /b 0
