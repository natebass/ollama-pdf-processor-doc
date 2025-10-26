# Generic JSON to CSV Converter (PowerShell Version)
# Takes all fields from JSON exactly as they are, no modifications
#
# Usage:
#   .\scripts\json_to_csv_generic.ps1 -InputFile "C:\Users\Shawn\Downloads\response.json"

param(
    [Parameter(Mandatory=$true)]
    [string]$InputFile,
    
    [Parameter(Mandatory=$false)]
    [string]$OutputFile
)

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Generic JSON to CSV Converter (PowerShell)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# Check if input file exists
if (-not (Test-Path $InputFile)) {
    Write-Host "Error: File not found: $InputFile" -ForegroundColor Red
    exit 1
}

# Generate output filename if not provided
if (-not $OutputFile) {
    $inputBaseName = [System.IO.Path]::GetFileNameWithoutExtension($InputFile)
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $OutputFile = "${inputBaseName}_converted_${timestamp}.csv"
}

Write-Host "Input file: $InputFile" -ForegroundColor Green
Write-Host "Output file: $OutputFile" -ForegroundColor Green
Write-Host ""

try {
    # Load and parse JSON
    Write-Host "Loading JSON data..." -ForegroundColor Yellow
    $jsonContent = Get-Content -Path $InputFile -Raw -Encoding UTF8
    $jsonData = $jsonContent | ConvertFrom-Json
    
    $csvData = @()
    
    # Handle different JSON structures
    if ($jsonData.individual_results) {
        Write-Host "Detected bulk chat response format" -ForegroundColor Green
        $csvData = $jsonData.individual_results
    }
    elseif ($jsonData -is [Array]) {
        Write-Host "Detected array format" -ForegroundColor Green
        $csvData = $jsonData
    }
    else {
        Write-Host "Detected single object format" -ForegroundColor Green
        $csvData = @($jsonData)
    }
    
    if ($csvData.Count -eq 0) {
        Write-Host "No data found to convert" -ForegroundColor Red
        exit 1
    }
    
    Write-Host "Converting to CSV format..." -ForegroundColor Yellow
    
    # Convert to CSV - PowerShell will automatically detect all properties
    $csvData | Export-Csv -Path $OutputFile -NoTypeInformation -Encoding UTF8
    
    Write-Host "Successfully created CSV file: $OutputFile" -ForegroundColor Green
    Write-Host "Exported $($csvData.Count) rows" -ForegroundColor Green
    
    # Show first few column names
    $firstObject = $csvData[0]
    $properties = $firstObject.PSObject.Properties.Name
    $columnPreview = $properties[0..4] -join ", "
    if ($properties.Count -gt 5) { $columnPreview += "..." }
    Write-Host "Columns: $columnPreview" -ForegroundColor Green
    
    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "Conversion completed successfully!" -ForegroundColor Green
    Write-Host "Output: $OutputFile" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Cyan
    
} catch {
    Write-Host "Error processing file: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
