@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "launcher=output\building_lod\diagnostics\Phase456\native\run14.ps1"
if not exist "%launcher%" goto missing
if not exist "tmp\phase456\candidate.txt" goto missing
set "PSModulePath=%SystemRoot%\System32\WindowsPowerShell\v1.0\Modules"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%launcher%"
if errorlevel 1 goto failed
exit /b 0

:missing
echo The native development build is not installed here. Use run.bat for the original game.
goto wait
:failed
echo Native launch failed. See the error above.
:wait
pause
exit /b 1
