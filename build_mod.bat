@echo off
cd /d "%~dp0"
call gradlew.bat build
if errorlevel 1 (
    echo.
    echo Build failed. Check Java 17 and the messages above.
    pause
    exit /b 1
)
echo.
echo Mod built: build\libs\webcampose-1.0.0.jar
pause
