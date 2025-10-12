# Ollama PDF Processor Setup Script
# This script helps set up the project on Windows

Write-Host "🚀 Setting up Ollama PDF Processor..." -ForegroundColor Green

# Check if Docker is installed
try {
    docker --version | Out-Null
    Write-Host "✅ Docker is installed" -ForegroundColor Green
} catch {
    Write-Host "❌ Docker is not installed. Please install Docker Desktop first." -ForegroundColor Red
    exit 1
}

# Check if Docker Compose is available
try {
    docker-compose --version | Out-Null
    Write-Host "✅ Docker Compose is available" -ForegroundColor Green
} catch {
    Write-Host "❌ Docker Compose is not available. Please update Docker Desktop." -ForegroundColor Red
    exit 1
}

# Check if Ollama is installed
try {
    ollama --version | Out-Null
    Write-Host "✅ Ollama is installed" -ForegroundColor Green
} catch {
    Write-Host "⚠️  Ollama is not installed or not in PATH" -ForegroundColor Yellow
    Write-Host "Please install Ollama from https://ollama.ai" -ForegroundColor Yellow
}

# Create uploads directory
if (!(Test-Path "uploads")) {
    New-Item -ItemType Directory -Path "uploads"
    Write-Host "✅ Created uploads directory" -ForegroundColor Green
} else {
    Write-Host "✅ Uploads directory already exists" -ForegroundColor Green
}

# Check if .env exists
if (!(Test-Path ".env")) {
    Write-Host "❌ .env file not found. Using default configuration." -ForegroundColor Red
} else {
    Write-Host "✅ .env file found" -ForegroundColor Green
}

Write-Host "`n🐳 Starting Docker services..." -ForegroundColor Blue
docker-compose up -d

Write-Host "`n⏳ Waiting for services to start..." -ForegroundColor Blue
Start-Sleep -Seconds 10

# Check service status
Write-Host "`n📊 Service Status:" -ForegroundColor Blue
docker-compose ps

Write-Host "`n🎉 Setup complete!" -ForegroundColor Green
Write-Host "`nServices are available at:" -ForegroundColor White
Write-Host "  • API Documentation: http://localhost:8000/docs" -ForegroundColor Cyan
Write-Host "  • Health Check: http://localhost:8000/health" -ForegroundColor Cyan
Write-Host "  • pgAdmin: http://localhost:5050 (admin@example.com / admin123)" -ForegroundColor Cyan

Write-Host "`n📝 Next steps:" -ForegroundColor White
Write-Host "  1. Ensure Ollama is running: ollama serve" -ForegroundColor Gray
Write-Host "  2. Pull a model: ollama pull llama2" -ForegroundColor Gray
Write-Host "  3. Test the health endpoint: curl http://localhost:8000/health" -ForegroundColor Gray
Write-Host "  4. Upload a PDF via the API docs at http://localhost:8000/docs" -ForegroundColor Gray

Read-Host "`nPress Enter to exit"
