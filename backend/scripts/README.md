# 🤖 Ask All Documents Script

This script queries all completed PDF documents in your database with a single question, saves the results to CSV, and stores them in Postgres for future retrieval.

## ✨ Features

- 📄 Processes all completed documents in your database
- 🤖 Uses your configured Ollama model for AI responses  
- 💾 Saves results to CSV file
- 🗄️ Stores results in `ai_qa_results` Postgres table
- 🔄 Updates existing Q&A pairs if you ask the same question again
- ⚡ Progress tracking with detailed output

## 🚀 Usage

### Basic Usage
```powershell
# Ask a simple question to all documents
python scripts/ask_all_documents.py "What is the main topic of this document?"

# Ask for summaries
python scripts/ask_all_documents.py "Summarize this document in 3 sentences."

# Ask specific questions
python scripts/ask_all_documents.py "What are the key findings mentioned in this document?"
```

### Advanced Options
```powershell
# Specify custom output filename
python scripts/ask_all_documents.py "What is this about?" --output my_results.csv

# Use a different AI model (if available)
python scripts/ask_all_documents.py "Summarize this" --model llama3.2-vision

# Short form flags
python scripts/ask_all_documents.py "What is this?" -o results.csv -m llama2
```

## 📋 Prerequisites

1. **Postgres Database Running**: Your local Postgres must be running with the connection URL configured in your app settings
2. **Ollama Service**: Make sure Ollama is running with your configured model available
3. **Completed Documents**: You need documents in your database with `status = 'completed'`

## 🗂️ Output Files

### CSV File (`qa_results.csv`)
```csv
document_id,document_filename,question,response,timestamp
123e4567-e89b-12d3-a456-426614174000,report.pdf,"What is this about?","This document discusses...",2025-09-10T07:08:53.123456
789e0123-e89b-12d3-a456-426614174001,manual.pdf,"What is this about?","This is a technical manual...",2025-09-10T07:08:54.654321
```

### Postgres Table (`ai_qa_results`)
The script automatically creates and populates this table:
```sql
-- View all Q&A results
SELECT * FROM ai_qa_results;

-- Find all responses for a specific question
SELECT document_filename, response 
FROM ai_qa_results 
WHERE question = 'What is the main topic of this document?';

-- Get latest Q&A for each document  
SELECT DISTINCT ON (document_id) document_filename, question, response, created_at
FROM ai_qa_results 
ORDER BY document_id, created_at DESC;
```

## 📊 Example Output

```
🤖 Asking all documents: 'What is the main topic of this document?'
📊 Using model: llama2
💾 Output file: qa_results.csv
------------------------------------------------------------
✓ Database tables created/verified
✓ Ollama service connected
📄 Found 5 completed documents

[1/5] Processing: annual_report_2023.pdf
    ✓ Response: This document is the company's annual report for 2023, covering financial...

[2/5] Processing: user_manual.pdf  
    ✓ Response: This is a comprehensive user manual for the XYZ software platform...

[3/5] Processing: research_paper.pdf
    ✓ Response: This research paper investigates the effects of machine learning...

[4/5] Processing: policy_document.pdf
    ✓ Response: This document outlines the company's new data privacy policy...

[5/5] Processing: technical_spec.pdf
    ✓ Response: This technical specification document details the API endpoints...

------------------------------------------------------------
✅ Processing complete!
📊 Processed 5 documents in 23.45 seconds
💾 Results saved to: qa_results.csv
🗄️  Results stored in Postgres table: ai_qa_results

📝 You can now query the ai_qa_results table for future AI questions!
```

## 🔧 Troubleshooting

### Common Issues

1. **"No completed documents found"**
   - Upload some PDFs using `/documents/upload` or `/bulk-upload/documents`
   - Wait for background processing to complete
   - Check document status: `SELECT filename, status FROM documents;`

2. **"Ollama connection failed"**  
   - Ensure Ollama is running: `ollama serve`
   - Check if your model exists: `ollama list`
   - Pull the model if needed: `ollama pull llama2`

3. **Database connection errors**
   - Verify Postgres is running on `localhost:5432`
   - Check your database credentials in `app/core/config.py`
   - Test connection: `psql -h localhost -U postgres -d postgres`

4. **"psycopg2 not found"**
   - Install database driver: `pip install psycopg2` (or `psycopg2-binary`)

## 🎯 Use Cases

- **Document Summarization**: Ask for summaries of all uploaded documents
- **Topic Extraction**: Find main topics across your document collection
- **Key Information Mining**: Extract specific data points from multiple documents
- **Content Analysis**: Analyze themes, sentiment, or specific criteria across documents
- **Batch Processing**: Process large document collections efficiently

## 🔍 Future Queries

After running the script, you can query the stored results:

```sql
-- Get all summaries
SELECT document_filename, response 
FROM ai_qa_results 
WHERE question LIKE '%summarize%';

-- Find documents about specific topics
SELECT document_filename, response
FROM ai_qa_results 
WHERE response ILIKE '%machine learning%';

-- Count Q&A pairs per document
SELECT document_filename, COUNT(*) as qa_count
FROM ai_qa_results 
GROUP BY document_filename
ORDER BY qa_count DESC;
```

This creates a searchable knowledge base of AI-generated insights about your documents! 🎉
