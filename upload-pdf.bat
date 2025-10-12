@echo off
REM Ollama PDF Processor - Upload Batch Script
REM Simple wrapper for the PowerShell upload script

if "%1"=="" (
    echo.
    echo 📄 Ollama PDF Processor - Upload Tool
    echo =====================================
    echo.
    echo Usage: upload-pdf.bat "path\to\your\document.pdf" [options]
    echo.
    echo Options:
    echo   -wait    Wait for processing to complete
    echo.
    echo Examples:
    echo   upload-pdf.bat "C:\Documents\sample.pdf"
    echo   upload-pdf.bat ".\sample.pdf" -wait
    echo.
    goto :eof
)

set PDF_PATH=%1
set EXTRA_ARGS=

REM Check for -wait parameter
if "%2"=="-wait" set EXTRA_ARGS=-WaitForProcessing

REM Check if PowerShell script exists
if not exist "upload-pdf.ps1" (
    echo ❌ Error: upload-pdf.ps1 script not found in current directory
    echo 💡 Make sure you're running this from the ollama-pdf-processor directory
    goto :eof
)

REM Run the PowerShell script
echo 🚀 Starting PDF upload...
powershell -ExecutionPolicy Bypass -File "upload-pdf.ps1" -PdfPath "%PDF_PATH%" %EXTRA_ARGS%

pause
