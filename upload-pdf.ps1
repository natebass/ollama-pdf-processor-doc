# Ollama PDF Processor - Upload Script
# Simple PowerShell script to upload PDF files

param(
    [Parameter(Mandatory=$true, HelpMessage="Path to the PDF file to upload")]
    [string]$PdfPath,
    
    [Parameter(Mandatory=$false, HelpMessage="API base URL")]
    [string]$ApiUrl = "http://localhost:8000",
    
    [Parameter(Mandatory=$false, HelpMessage="Wait for processing to complete")]
    [switch]$WaitForProcessing
)

# Colors for output
$Green = "Green"
$Red = "Red"
$Yellow = "Yellow"
$Cyan = "Cyan"

function Write-ColorOutput {
    param($Message, $Color = "White")
    Write-Host $Message -ForegroundColor $Color
}

function Test-ApiConnection {
    try {
        $response = Invoke-RestMethod -Uri "$ApiUrl/health" -Method Get -TimeoutSec 5
        return $true
    } catch {
        return $false
    }
}

function Upload-PDF {
    param($FilePath)
    
    if (!(Test-Path $FilePath)) {
        Write-ColorOutput "❌ Error: File not found: $FilePath" $Red
        exit 1
    }
    
    if (!(Get-Item $FilePath).Extension.ToLower() -eq ".pdf") {
        Write-ColorOutput "❌ Error: File must be a PDF (.pdf extension required)" $Red
        exit 1
    }
    
    $fileSize = (Get-Item $FilePath).Length
    $fileSizeMB = [math]::Round($fileSize / 1MB, 2)
    
    if ($fileSizeMB -gt 50) {
        Write-ColorOutput "❌ Error: File size ($fileSizeMB MB) exceeds 50MB limit" $Red
        exit 1
    }
    
    Write-ColorOutput "📄 Uploading: $(Split-Path $FilePath -Leaf) ($fileSizeMB MB)" $Cyan
    
    try {
        $uploadUri = "$ApiUrl/documents/upload"
        $response = Invoke-RestMethod -Uri $uploadUri -Method Post -Form @{
            file = Get-Item -Path $FilePath
        } -ContentType "multipart/form-data"
        
        Write-ColorOutput "✅ Upload successful!" $Green
        Write-ColorOutput "📋 Document ID: $($response.id)" $Cyan
        Write-ColorOutput "📊 Status: $($response.status)" $Cyan
        Write-ColorOutput "📅 Created: $($response.created_at)" $Cyan
        
        return $response
        
    } catch {
        Write-ColorOutput "❌ Upload failed: $($_.Exception.Message)" $Red
        exit 1
    }
}

function Wait-ForProcessing {
    param($DocumentId, $TimeoutMinutes = 5)
    
    Write-ColorOutput "⏳ Waiting for processing to complete..." $Yellow
    
    $startTime = Get-Date
    $timeout = $startTime.AddMinutes($TimeoutMinutes)
    
    while ((Get-Date) -lt $timeout) {
        try {
            $statusUri = "$ApiUrl/documents/$DocumentId"
            $response = Invoke-RestMethod -Uri $statusUri -Method Get
            $status = $response.status
            
            Write-ColorOutput "📊 Status: $status" $Cyan
            
            switch ($status) {
                "completed" {
                    Write-ColorOutput "🎉 Processing completed successfully!" $Green
                    Write-ColorOutput "📄 Pages: $($response.page_count)" $Cyan
                    Write-ColorOutput "⏰ Processed at: $($response.processed_at)" $Cyan
                    return $response
                }
                "failed" {
                    $errorMsg = $response.processing_error ?? "Unknown error"
                    Write-ColorOutput "❌ Processing failed: $errorMsg" $Red
                    exit 1
                }
                "processing" {
                    Write-ColorOutput "🔄 Still processing..." $Yellow
                }
                "pending" {
                    Write-ColorOutput "⏰ Waiting to start processing..." $Yellow
                }
            }
            
            Start-Sleep -Seconds 3
            
        } catch {
            Write-ColorOutput "❌ Error checking status: $($_.Exception.Message)" $Red
            exit 1
        }
    }
    
    Write-ColorOutput "⏰ Timeout: Processing took longer than $TimeoutMinutes minutes" $Yellow
    Write-ColorOutput "💡 Document may still be processing. Check status later with:" $Cyan
    Write-ColorOutput "   Invoke-RestMethod -Uri '$ApiUrl/documents/$DocumentId' -Method Get" $Cyan
}

# Main execution
Write-ColorOutput "🚀 Ollama PDF Processor - Upload Tool" $Green
Write-ColorOutput "=================================================" $Green

# Check API connection
Write-ColorOutput "🔍 Checking API connection..." $Cyan
if (!(Test-ApiConnection)) {
    Write-ColorOutput "❌ Cannot connect to API at $ApiUrl" $Red
    Write-ColorOutput "💡 Make sure the system is running: docker-compose ps" $Yellow
    exit 1
}
Write-ColorOutput "✅ API connection successful" $Green

# Upload PDF
$uploadResult = Upload-PDF -FilePath $PdfPath

# Wait for processing if requested
if ($WaitForProcessing) {
    $finalResult = Wait-ForProcessing -DocumentId $uploadResult.id
    
    Write-ColorOutput "`n🎯 Next Steps:" $Green
    Write-ColorOutput "1. Search your document:" $Cyan
    Write-ColorOutput "   Invoke-RestMethod -Uri '$ApiUrl/search' -Method Post -Body (ConvertTo-Json @{query='your search terms'}) -ContentType 'application/json'" $Cyan
    
    Write-ColorOutput "`n2. Chat with your document:" $Cyan
    Write-ColorOutput "   Invoke-RestMethod -Uri '$ApiUrl/chat' -Method Post -Body (ConvertTo-Json @{message='What is this document about?'}) -ContentType 'application/json'" $Cyan
    
    Write-ColorOutput "`n3. View in browser:" $Cyan
    Write-ColorOutput "   http://localhost:8000/docs" $Cyan
    
} else {
    Write-ColorOutput "`n💡 To wait for processing, add -WaitForProcessing flag" $Yellow
    Write-ColorOutput "💡 Check processing status:" $Cyan
    Write-ColorOutput "   Invoke-RestMethod -Uri '$ApiUrl/documents/$($uploadResult.id)' -Method Get" $Cyan
}

Write-ColorOutput "`n🎉 Done! Document uploaded successfully!" $Green
