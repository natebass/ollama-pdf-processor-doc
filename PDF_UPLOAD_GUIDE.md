# PDF Upload Guide - Ollama PDF Processor

This guide explains how to upload PDF files to the Ollama PDF Processor system using various methods.

## Prerequisites

Before uploading PDFs, ensure:
1. ✅ The system is running: `docker-compose ps`
2. ✅ API is accessible: Visit http://localhost:8000/health
3. ✅ Ollama is running with llama3.2-vision model

## Upload Methods

### 1. Using the Web Interface (Swagger UI)

The easiest way to upload PDFs is through the built-in API documentation:

1. **Open the API documentation**: http://localhost:8000/docs
2. **Find the Upload endpoint**: Look for `POST /documents/upload`
3. **Click "Try it out"**
4. **Choose your PDF file**: Click "Choose file" and select your PDF
5. **Execute**: Click the blue "Execute" button
6. **View response**: Check the response for document ID and processing status

### 2. Using cURL (Command Line)

#### Basic Upload
```bash
curl -X POST "http://localhost:8000/documents/upload" \
     -H "accept: application/json" \
     -H "Content-Type: multipart/form-data" \
     -F "file=@/path/to/your/document.pdf"
```

#### PowerShell Example (Windows)
```powershell
$uri = "http://localhost:8000/documents/upload"
$filePath = "C:\Users\YourName\Documents\sample.pdf"

Invoke-RestMethod -Uri $uri -Method Post -Form @{
    file = Get-Item -Path $filePath
} -ContentType "multipart/form-data"
```

#### Example Response
```json
{
  "id": "123e4567-e89b-12d3-a456-426614174000",
  "filename": "abc123.pdf",
  "original_filename": "my-document.pdf",
  "file_path": "./uploads/abc123.pdf",
  "file_size": 2048576,
  "mime_type": "application/pdf",
  "status": "pending",
  "page_count": null,
  "processing_error": null,
  "created_at": "2025-09-10T05:15:30.123456",
  "updated_at": "2025-09-10T05:15:30.123456",
  "processed_at": null
}
```

### 3. Using Python

#### Simple Upload Script
```python
import requests

def upload_pdf(file_path, api_url="http://localhost:8000"):
    """Upload a PDF file to the processor"""
    upload_url = f"{api_url}/documents/upload"
    
    with open(file_path, 'rb') as file:
        files = {'file': file}
        response = requests.post(upload_url, files=files)
    
    if response.status_code == 200:
        return response.json()
    else:
        raise Exception(f"Upload failed: {response.text}")

# Example usage
try:
    result = upload_pdf("path/to/your/document.pdf")
    print(f"Document uploaded successfully!")
    print(f"Document ID: {result['id']}")
    print(f"Status: {result['status']}")
except Exception as e:
    print(f"Error: {e}")
```

#### Advanced Python Script with Status Monitoring
```python
import requests
import time
import json

class PDFUploader:
    def __init__(self, api_url="http://localhost:8000"):
        self.api_url = api_url
    
    def upload_pdf(self, file_path):
        """Upload PDF and return document info"""
        upload_url = f"{self.api_url}/documents/upload"
        
        with open(file_path, 'rb') as file:
            files = {'file': file}
            response = requests.post(upload_url, files=files)
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Upload failed: {response.text}")
    
    def get_document_status(self, document_id):
        """Check processing status of a document"""
        status_url = f"{self.api_url}/documents/{document_id}"
        response = requests.get(status_url)
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Status check failed: {response.text}")
    
    def wait_for_processing(self, document_id, timeout=300):
        """Wait for document processing to complete"""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            doc_info = self.get_document_status(document_id)
            status = doc_info['status']
            
            print(f"Status: {status}")
            
            if status == 'completed':
                print("✅ Processing completed!")
                return doc_info
            elif status == 'failed':
                error = doc_info.get('processing_error', 'Unknown error')
                raise Exception(f"❌ Processing failed: {error}")
            
            time.sleep(2)  # Wait 2 seconds before checking again
        
        raise Exception(f"⏰ Timeout: Processing took longer than {timeout} seconds")

# Example usage
uploader = PDFUploader()

try:
    # Upload the PDF
    print("📄 Uploading PDF...")
    result = uploader.upload_pdf("path/to/your/document.pdf")
    document_id = result['id']
    print(f"✅ Upload successful! Document ID: {document_id}")
    
    # Wait for processing
    print("⏳ Waiting for processing...")
    final_result = uploader.wait_for_processing(document_id)
    
    print(f"🎉 Document ready!")
    print(f"📊 Pages: {final_result['page_count']}")
    print(f"📅 Processed at: {final_result['processed_at']}")
    
except Exception as e:
    print(f"❌ Error: {e}")
```

### 4. Using JavaScript/Node.js

```javascript
const fetch = require('node-fetch');
const FormData = require('form-data');
const fs = require('fs');

async function uploadPDF(filePath, apiUrl = 'http://localhost:8000') {
    const form = new FormData();
    form.append('file', fs.createReadStream(filePath));
    
    try {
        const response = await fetch(`${apiUrl}/documents/upload`, {
            method: 'POST',
            body: form
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const result = await response.json();
        console.log('📄 Upload successful!');
        console.log(`Document ID: ${result.id}`);
        console.log(`Status: ${result.status}`);
        
        return result;
    } catch (error) {
        console.error('❌ Upload failed:', error);
        throw error;
    }
}

// Example usage
uploadPDF('./path/to/your/document.pdf')
    .then(result => {
        console.log('✅ Done!', result);
    })
    .catch(error => {
        console.error('❌ Error:', error);
    });
```

## File Requirements

### Supported Formats
- ✅ **PDF files only** (`.pdf` extension)
- ❌ Other formats are not supported

### File Size Limits
- 📏 **Maximum size**: 50 MB per file
- 💡 **Tip**: Compress large PDFs before uploading

### Content Requirements
- ✅ **Text-based PDFs**: Best results
- ✅ **Scanned PDFs with text layer**: Supported
- ⚠️ **Image-only PDFs**: Limited text extraction
- ❌ **Password-protected PDFs**: Not supported

## Processing Status

After upload, documents go through these stages:

1. **`pending`** - Just uploaded, waiting to be processed
2. **`processing`** - Currently extracting text and creating chunks
3. **`completed`** - Ready for search and chat
4. **`failed`** - Processing error occurred

### Monitoring Processing Status

```bash
# Check document status
curl "http://localhost:8000/documents/{DOCUMENT_ID}"

# List all documents
curl "http://localhost:8000/documents"

# List only completed documents
curl "http://localhost:8000/documents?status=completed"
```

## What Happens During Processing

1. **📄 File Validation**: Check format and size
2. **💾 Storage**: Save to secure uploads directory
3. **🔍 Text Extraction**: Extract text from all pages using PyPDF2
4. **✂️ Text Chunking**: Split into searchable chunks (1000 chars with 200 overlap)
5. **🏷️ Metadata Extraction**: Store PDF metadata and page information
6. **💾 Database Storage**: Save chunks and metadata to PostgreSQL
7. **✅ Completion**: Mark as ready for search and chat

## Troubleshooting

### Common Upload Errors

**File too large**
```json
{
  "detail": "File size exceeds maximum limit of 50MB"
}
```
**Solution**: Compress your PDF or split into smaller files

**Wrong file type**
```json
{
  "detail": "Only PDF files are allowed"
}
```
**Solution**: Ensure file has `.pdf` extension and is actually a PDF

**Processing failed**
```json
{
  "status": "failed",
  "processing_error": "No extractable text found in PDF"
}
```
**Solution**: PDF might be image-only. Try OCR or use text-based PDF

### Checking System Health

```bash
# Health check
curl http://localhost:8000/health

# Check if Ollama is connected
curl http://localhost:8000/ollama/models
```

### Viewing Logs

```bash
# API logs
docker-compose logs api --tail=20

# All services
docker-compose logs --tail=20
```

## After Upload: Next Steps

Once your PDF is processed (status = "completed"), you can:

### 1. Search Your Documents
```bash
curl -X POST "http://localhost:8000/search" \
     -H "Content-Type: application/json" \
     -d '{
       "query": "your search terms",
       "limit": 5
     }'
```

### 2. Chat with Your Documents
```bash
curl -X POST "http://localhost:8000/chat" \
     -H "Content-Type: application/json" \
     -d '{
       "message": "What is this document about?",
       "context_limit": 5
     }'
```

### 3. Get Document Chunks
```bash
curl "http://localhost:8000/documents/{DOCUMENT_ID}/chunks"
```

## Best Practices

### 📋 Document Preparation
- ✅ Use text-based PDFs when possible
- ✅ Ensure good quality scans if using scanned documents
- ✅ Remove passwords before uploading
- ✅ Keep file sizes under 50MB

### 🚀 Performance Tips
- ✅ Upload documents during off-peak hours for faster processing
- ✅ Wait for processing to complete before searching
- ✅ Use specific search terms for better results

### 🔒 Security
- ✅ Only upload documents you own or have permission to process
- ✅ Be aware that documents are stored on the system
- ✅ Use the delete endpoint to remove documents when done

## Example Complete Workflow

```bash
# 1. Upload PDF
UPLOAD_RESPONSE=$(curl -s -X POST "http://localhost:8000/documents/upload" \
                       -H "accept: application/json" \
                       -H "Content-Type: multipart/form-data" \
                       -F "file=@./my-document.pdf")

# 2. Extract document ID
DOCUMENT_ID=$(echo $UPLOAD_RESPONSE | jq -r '.id')
echo "Document ID: $DOCUMENT_ID"

# 3. Wait for processing (check every 5 seconds)
while true; do
    STATUS_RESPONSE=$(curl -s "http://localhost:8000/documents/$DOCUMENT_ID")
    STATUS=$(echo $STATUS_RESPONSE | jq -r '.status')
    echo "Status: $STATUS"
    
    if [ "$STATUS" = "completed" ]; then
        echo "✅ Processing complete!"
        break
    elif [ "$STATUS" = "failed" ]; then
        echo "❌ Processing failed!"
        break
    fi
    
    sleep 5
done

# 4. Search the document
curl -X POST "http://localhost:8000/search" \
     -H "Content-Type: application/json" \
     -d "{\"query\": \"main topic\", \"document_ids\": [\"$DOCUMENT_ID\"]}"

# 5. Chat with the document
curl -X POST "http://localhost:8000/chat" \
     -H "Content-Type: application/json" \
     -d "{\"message\": \"Summarize this document\", \"document_ids\": [\"$DOCUMENT_ID\"]}"
```

---

## Need Help?

- 📚 **API Documentation**: http://localhost:8000/docs
- 🔍 **Health Check**: http://localhost:8000/health  
- 📊 **Database Admin**: http://localhost:5050 (pgAdmin)
- 📋 **View Logs**: `docker-compose logs api`

Happy document processing! 🚀
