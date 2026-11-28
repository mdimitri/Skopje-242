@echo off
REM Skopje 242 - debug start: the normal game plus the live debug inspector (F8 pause + click, F6 send, F7 reload traffic).
REM Findings are dumped into the debug\ folder next to this file (see docs\live_debug.md).
set SK242_INSPECT=1
call "%~dp0run.bat" %*
