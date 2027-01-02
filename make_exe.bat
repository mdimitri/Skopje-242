@echo off
REM Optional: bundle the game into dist\Skopje242\Skopje242.exe (PyInstaller). Run run.bat once first.
REM NOTE: experimental - not verified in the cloud build environment.
setlocal
cd /d "%~dp0"
set /p PY=<".runtime\python.txt"
set /p WORLD=<".runtime\world.txt"
"%PY%" -m pip install --disable-pip-version-check pyinstaller || exit /b 1
"%PY%" -m PyInstaller --noconfirm --onedir --name Skopje242 --paths src --paths . --hidden-import sandboxes.activities.ajvar.scene --hidden-import sandboxes.activities.pigeon.game --hidden-import sandboxes.activities.rap.game --collect-data sandboxes.activities.rap --collect-all sandboxes.activities.sprint --add-data "assets\trees;assets\trees" --add-data "assets\cars\index.json;assets\cars" --add-data "assets\cars\*.glb;assets\cars" --add-data "assets\pigeon;assets\pigeon" --add-data "sandboxes\activities\ajvar\photo.fs;sandboxes\activities\ajvar" --add-data "sandboxes\activities\ajvar\table.fs;sandboxes\activities\ajvar" --add-data "sandboxes\activities\ajvar\table.vs;sandboxes\activities\ajvar" --add-data "assets\ajvar;assets\ajvar" --add-data "assets\fonts;assets\fonts" --hidden-import smart_editor --hidden-import smartEditor --add-data "smartEditor\profile.json;smartEditor" --add-data "missions\*.md;missions" --add-data "missions\catalog.json;missions" --add-data "assets\side quests;assets\side quests" --add-data "assets\interiors;assets\interiors" --add-binary "src\renderer_v2\geometry.dll;renderer_v2" --add-data "src\renderer_v2\meshoptimizer-LICENSE.txt;renderer_v2" --add-data "src\renderer_v2\shaders;renderer_v2\shaders" --collect-all pyray --collect-all raylib src\main.py || exit /b 1
mkdir dist\Skopje242\data\cache 2>nul
xcopy /E /I /Y "%WORLD%" dist\Skopje242\data\cache\world >nul
echo @echo off> dist\Skopje242\play.bat
echo "%%~dp0Skopje242.exe" --world "%%~dp0data\cache\world">> dist\Skopje242\play.bat
echo Done: dist\Skopje242\play.bat
