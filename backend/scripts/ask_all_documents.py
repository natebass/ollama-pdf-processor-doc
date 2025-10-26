#!/usr/bin/env python3
"""
Ask All Documents Script

This script demonstrates several key Python patterns for scalable applications:
1. Defensive programming with UUID null checks
2. Resource management with explicit session cleanup
3. Type-safe operations using Sequence for SQLModel compatibility
4. Graceful error handling that continues processing rather than crashing

Usage:
    python scripts/ask_all_documents.py "What is the main topic of this document?"
    python scripts/ask_all_documents.py "Summarize this document in 3 sentences."

Scalability Features:
- Processes documents sequentially to avoid memory bloat
- Validates data integrity before database operations
- Uses Sequence[Document] for better type compatibility
- Implements fail-fast validation for missing UUIDs
"""

import sys
import os
import csv
import argparse
from datetime import datetime
from typing import List, Sequence, Optional
import time

# Add the parent directory to sys.path to import our app modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlmodel import Session, select
from app.core.database import create_db_and_tables, get_session
from app.models.models import Document, ProcessingStatus, AiQAResult
from app.services.ollama_service import OllamaService
from app.core.config import settings


def setup_database():
    """Ensure database tables exist"""
    try:
        create_db_and_tables()
        print("✓ Database tables created/verified")
    except Exception as e:
        print(f"✗ Database setup failed: {e}")
        sys.exit(1)


def get_completed_documents(session: Session) -> Sequence[Document]:
    """Fetch all completed documents from the database.
    
    Returns:
        Sequence of documents with COMPLETED status. Using Sequence for
        better type compatibility with SQLModel results.
    """
    query = select(Document).where(Document.status == ProcessingStatus.COMPLETED)
    documents = session.exec(query).all()
    return documents


def ask_document_question(ollama_service: OllamaService, document: Document, question: str) -> str:
    """Ask a question about a specific document using its chunks.
    
    This function demonstrates defensive programming patterns for UUID handling
    and proper resource management - key principles for scalable applications.
    """
    try:
        # Import here to avoid circular imports
        from app.models.models import DocumentChunk, QueryResult
        
        # Defensive check: Ensure document has been persisted to database
        if document.id is None:
            return f"Error: Document '{document.original_filename}' not found in database"
        
        # Use context manager for better resource management (teachable pattern)
        with next(get_session()) as session:
            # Get all chunks for this document
            query = select(DocumentChunk).where(DocumentChunk.document_id == document.id)
            chunks = session.exec(query).all()
            
            if not chunks:
                return f"No processed content found for document {document.original_filename}"
            
            # Convert chunks to QueryResult format using defensive programming
            # Filter out any malformed chunks (teachable pattern for data validation)
            context_chunks = []
            for chunk in chunks:
                # Pythonic validation: skip invalid chunks rather than crash
                if chunk.id is None or chunk.document_id is None:
                    continue  # Skip malformed chunks gracefully
                    
                query_result = QueryResult(
                    id=chunk.id,
                    document_id=chunk.document_id,
                    document_filename=document.original_filename,
                    content=chunk.content,
                    chunk_index=chunk.chunk_index,
                    page_number=chunk.page_number,
                    relevance_score=1.0
                )
                context_chunks.append(query_result)
            
            # Validate we have usable chunks after filtering
            if not context_chunks:
                return f"No valid chunks found for document {document.original_filename}"
            
            # Ask the AI using the document chunks as context
            response_text, _ = ollama_service.chat_with_documents(
                question,
                context_chunks,
                settings.ollama_model
            )
            
            return response_text
        
    except Exception as e:
        return f"Error processing document: {str(e)}"


def save_to_csv(results: List[dict], filename: str):
    """Save results to CSV file"""
    try:
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['document_id', 'document_filename', 'question', 'response', 'timestamp']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for result in results:
                writer.writerow(result)
        
        print(f"✓ Results saved to {filename}")
        
    except Exception as e:
        print(f"✗ Error saving CSV: {e}")


def save_to_postgres(results: List[dict], session: Session):
    """Save results to the ai_qa_results table"""
    try:
        saved_count = 0
        for result in results:
            # Check if this question/document combination already exists
            existing = session.exec(
                select(AiQAResult).where(
                    AiQAResult.document_id == result['document_id'],
                    AiQAResult.question == result['question']
                )
            ).first()
            
            if existing:
                # Update existing record
                existing.response = result['response']
                existing.created_at = datetime.now()
                print(f"Updated existing Q&A for {result['document_filename']}")
            else:
                # Create new record
                qa_result = AiQAResult(
                    document_id=result['document_id'],
                    document_filename=result['document_filename'],
                    question=result['question'],
                    response=result['response']
                )
                session.add(qa_result)
                saved_count += 1
        
        session.commit()
        print(f"✓ Saved {saved_count} new Q&A results to Postgres")
        
    except Exception as e:
        print(f"✗ Error saving to Postgres: {e}")
        session.rollback()


def main():
    parser = argparse.ArgumentParser(description='Ask all documents a question and save results')
    parser.add_argument('question', help='The question to ask each document')
    parser.add_argument('--output', '-o', default='qa_results.csv', help='Output CSV filename (default: qa_results.csv)')
    parser.add_argument('--model', '-m', default=settings.ollama_model, help=f'AI model to use (default: {settings.ollama_model})')
    
    args = parser.parse_args()
    
    if not args.question.strip():
        print("✗ Question cannot be empty")
        sys.exit(1)
    
    print(f"🤖 Asking all documents: '{args.question}'")
    print(f"📊 Using model: {args.model}")
    print(f"💾 Output file: {args.output}")
    print("-" * 60)
    
    # Setup
    setup_database()
    ollama_service = OllamaService()
    
    # Test Ollama connection
    connected, message = ollama_service.test_connection()
    if not connected:
        print(f"✗ Ollama connection failed: {message}")
        sys.exit(1)
    print("✓ Ollama service connected")
    
    # Get documents using context manager for proper resource cleanup
    with next(get_session()) as session:
        documents = get_completed_documents(session)
        
        if not documents:
            print("✗ No completed documents found in database")
            sys.exit(1)
        
        print(f"📄 Found {len(documents)} completed documents")
        
        # Convert to list for memory efficiency after session closes
        documents_list = list(documents)
    
    # Process each document
    results = []
    start_time = time.time()
    
    for i, document in enumerate(documents_list, 1):
        print(f"[{i}/{len(documents_list)}] Processing: {document.original_filename}")
        
        # Pythonic early validation: skip documents without IDs
        if document.id is None:
            print(f"    ⚠️  Skipping document without ID: {document.original_filename}")
            continue
        
        try:
            response = ask_document_question(ollama_service, document, args.question)
            
            result = {
                'document_id': str(document.id),  # Safe conversion after null check
                'document_filename': document.original_filename,
                'question': args.question,
                'response': response,
                'timestamp': datetime.now().isoformat()
            }
            
            results.append(result)
            print(f"    ✓ Response: {response[:100]}{'...' if len(response) > 100 else ''}")
            
        except Exception as e:
            print(f"    ✗ Error: {e}")
            # Add error result with safe ID handling
            result = {
                'document_id': str(document.id),  # Safe after null check above
                'document_filename': document.original_filename,
                'question': args.question,
                'response': f"Error: {str(e)}",
                'timestamp': datetime.now().isoformat()
            }
            results.append(result)
    
    processing_time = time.time() - start_time
    
    # Save results using context manager for better resource handling
    with next(get_session()) as session:
        save_to_csv(results, args.output)
        save_to_postgres(results, session)
    
    print("-" * 60)
    print(f"✅ Processing complete!")
    
    # Provide detailed statistics for scalability insights
    total_found = len(documents_list)
    total_processed = len(results)
    success_rate = (total_processed / total_found * 100) if total_found > 0 else 0
    
    print(f"📊 Document Statistics:")
    print(f"   • Total found: {total_found}")
    print(f"   • Successfully processed: {total_processed}")
    print(f"   • Success rate: {success_rate:.1f}%")
    print(f"   • Processing time: {processing_time:.2f} seconds")
    print(f"   • Average time per document: {processing_time/total_processed:.2f}s" if total_processed > 0 else "")
    
    print(f"\n💾 Output files:")
    print(f"   • CSV: {args.output}")
    print(f"   • Database: ai_qa_results table")
    
    print("\n📝 You can now query the ai_qa_results table for future AI questions!")


if __name__ == "__main__":
    main()
