# JSON to CSV Converter for Bulk Chat Responses (PowerShell Version)
#
# Usage:
#   .\scripts\convert_json_to_csv.ps1 -InputFile "C:\Users\Shawn\Downloads\response.json"
#   .\scripts\convert_json_to_csv.ps1 -InputFile "C:\Users\Shawn\Downloads\response.json" -OutputFile "custom.csv"

param(
    [Parameter(Mandatory=$true)]
    [string]$InputFile,
    
    [Parameter(Mandatory=$false)]
    [string]$OutputFile
)

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "JSON to CSV Converter for Bulk Chat Responses (PowerShell)" -ForegroundColor Cyan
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
    
    # Check if this is a bulk chat response
    if (-not $jsonData.individual_results) {
        Write-Host "No individual results found. This might not be a bulk chat response." -ForegroundColor Red
        Write-Host "Expected JSON structure with 'individual_results' array." -ForegroundColor Red
        exit 1
    }
    
    Write-Host "Extracting individual results..." -ForegroundColor Yellow
    
    # Create array for CSV data
    $csvData = @()
    
    foreach ($result in $jsonData.individual_results) {
        $row = [PSCustomObject]@{
            document_id = $result.document_id
            document_filename = $result.document_filename
            student_name = if ($result.student_name) { $result.student_name } else { "Not specified" }
            question = $result.question
            response = $result.response
            processing_time_ms = $result.processing_time_ms
            success = $result.success
            error_message = if ($result.error_message) { $result.error_message } else { "" }
        }
        $csvData += $row
    }
    
    # Export to CSV
    Write-Host "Writing to CSV..." -ForegroundColor Yellow
    $csvData | Export-Csv -Path $OutputFile -NoTypeInformation -Encoding UTF8
    
    Write-Host "Successfully created CSV file: $OutputFile" -ForegroundColor Green
    Write-Host "Exported $($csvData.Count) document results" -ForegroundColor Green
    
    # Create summary file if summary info exists
    if ($jsonData.question_asked) {
        $summaryFile = $OutputFile.Replace('.csv', '_summary.txt')
        
        Write-Host "Creating summary file..." -ForegroundColor Yellow
        
        $summaryContent = "BULK CHAT ANALYSIS SUMMARY`n"
        $summaryContent += "==================================================`n`n"
        $summaryContent += "Question Asked: $($jsonData.question_asked)`n"
        $summaryContent += "Total Documents: $($jsonData.total_documents)`n"
        $summaryContent += "Processed Successfully: $($jsonData.processed_documents)`n"
        $summaryContent += "Failed: $($jsonData.failed_documents)`n"
        $summaryContent += "Total Processing Time: $($jsonData.total_processing_time_ms) ms`n`n"
        $summaryContent += "COMPREHENSIVE SUMMARY:`n"
        $summaryContent += "------------------------------`n"
        $summaryContent += $jsonData.comprehensive_summary
        
        $summaryContent | Out-File -FilePath $summaryFile -Encoding UTF8
        Write-Host "Summary saved to: $summaryFile" -ForegroundColor Green
    }
    
    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "Conversion completed successfully!" -ForegroundColor Green
    Write-Host "Results: $OutputFile" -ForegroundColor Green
    if ($summaryFile) {
        Write-Host "Summary: $summaryFile" -ForegroundColor Green
    }
    Write-Host "============================================================" -ForegroundColor Cyan
    
} catch {
    Write-Host "Error processing file: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
