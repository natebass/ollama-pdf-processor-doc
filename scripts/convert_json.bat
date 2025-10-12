@echo off
REM JSON to CSV Converter Batch File
REM Usage: convert_json.bat "path\to\response.json"

if "%1"=="" (
    echo Usage: convert_json.bat "path\to\response.json"
    echo Example: convert_json.bat "C:\Users\Shawn\Downloads\response.json"
    pause
    exit /b 1
)

echo Converting JSON to CSV...
python scripts\json_to_csv.py "%1"

if %errorlevel% neq 0 (
    echo Python script failed, trying PowerShell script...
    powershell -ExecutionPolicy Bypass -File "scripts\convert_json_to_csv.ps1" -InputFile "%1"
)

pause
