from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, select
from typing import List, Optional
import os
import shutil
import uuid
import time
import logging
from datetime import datetime, timezone

from app.core.config import settings
from app.core.database import create_db_and_tables, get_session
from app.models.models import (
    Document, DocumentCreate, DocumentRead, DocumentUpdate,
    DocumentChunk, DocumentChunkCreate, DocumentChunkRead,
    QueryRequest, QueryResponse, QueryResult,
    ChatRequest, ChatResponse,
    ProcessingStatus,
    DocumentNextSteps, ComprehensiveNextStepsResponse,
    BulkChatRequest, BulkChatResponse, DocumentChatResult
)
from app.services.pdf_processor import PDFProcessor
from app.services.ollama_service import OllamaService
from app.routers import bulk_upload, next_steps_analysis

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize services
pdf_processor = PDFProcessor()
ollama_service = OllamaService()

# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Local Assessment (Iready/IExcel) processing system. Create your own private AI Learning Coach!"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(bulk_upload.router)
app.include_router(next_steps_analysis.router)


@app.on_event("startup")
async def on_startup():
    """Initialize database on startup"""
    create_db_and_tables()
    logger.info("Application started successfully")


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Welcome to Ollama PDF Processor",
        "version": settings.app_version,
        "docs": "/docs"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    # Test database connection
    try:
        session = next(get_session())
        session.exec(select(Document).limit(1))
        db_status = "healthy"
    except Exception as e:
        db_status = f"error: {str(e)}"
    
    # Test Ollama connection
    ollama_connected, ollama_message = ollama_service.test_connection()
    
    return {
        "status": "healthy" if db_status == "healthy" and ollama_connected else "unhealthy",
        "database": db_status,
        "ollama": {
            "connected": ollama_connected,
            "message": ollama_message,
            "available_models": ollama_service.get_available_models()
        }
    }


# Document Management Endpoints

@app.post("/documents/upload", response_model=DocumentRead)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    session: Session = Depends(get_session)
):
    """Upload a PDF document"""
    
    # Validate file
    if not file.filename or not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    
    if file.size is not None and file.size > settings.max_file_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=400, 
            detail=f"File size exceeds maximum limit of {settings.max_file_size_mb}MB"
        )
    
    try:
        # Generate unique filename
        file_id = str(uuid.uuid4())
        filename = f"{file_id}.pdf"
        file_path = os.path.join(settings.upload_dir, filename)
        
        # Save file
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Create document record
        document_data = DocumentCreate(
            filename=filename,
            original_filename=file.filename or "",
            file_path=file_path,
            file_size=file.size if file.size is not None else 0,
            status=ProcessingStatus.PENDING
        )
        
        document = Document.model_validate(document_data)
        session.add(document)
        session.commit()
        session.refresh(document)
        
        # Schedule background processing
        if document.id is None:
            raise HTTPException(status_code=500, detail="Document ID is None after creation")
        background_tasks.add_task(process_document_background, document.id, file_path)
        
        return document
        
    except Exception as e:
        logger.error(f"Error uploading document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def process_document_background(document_id: uuid.UUID, file_path: str):
    """Background task to process uploaded PDF"""
    session = next(get_session())
    
    try:
        # Update status to processing
        document = session.get(Document, document_id)
        if not document:
            logger.error(f"Document {document_id} not found")
            return
        
        document.status = ProcessingStatus.PROCESSING
        document.updated_at = datetime.utcnow()
        session.commit()
        
        # Process PDF
        success, error_message, chunks_data = pdf_processor.process_pdf_file(file_path, document_id)
        
        if success:
            # Save chunks to database
            for chunk_data in chunks_data:
                chunk = DocumentChunk(**chunk_data)
                session.add(chunk)
            
            # Update document status
            document.status = ProcessingStatus.COMPLETED
            document.processed_at = datetime.utcnow()
            document.page_count = len(set(chunk['page_number'] for chunk in chunks_data))
            
        else:
            document.status = ProcessingStatus.FAILED
            document.processing_error = error_message
        
        document.updated_at = datetime.utcnow()
        session.commit()
        
        logger.info(f"Document processing completed for {document_id}: {'success' if success else 'failed'}")
        
    except Exception as e:
        logger.error(f"Error in background processing: {e}")
        if document:
            document.status = ProcessingStatus.FAILED
            document.processing_error = str(e)
            document.updated_at = datetime.utcnow()
            session.commit()
    
    finally:
        session.close()


@app.get("/documents", response_model=List[DocumentRead])
async def list_documents(
    skip: int = 0,
    limit: int = 100,
    status: Optional[ProcessingStatus] = None,
    session: Session = Depends(get_session)
):
    """List documents with optional filtering"""
    query = select(Document)
    
    if status:
        query = query.where(Document.status == status)
    
    from sqlmodel import desc
    query = query.offset(skip).limit(limit).order_by(desc(Document.created_at))
    documents = session.exec(query).all()
    
    return documents


@app.get("/documents/{document_id}", response_model=DocumentRead)
async def get_document(document_id: uuid.UUID, session: Session = Depends(get_session)):
    """Get specific document"""
    document = session.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@app.delete("/documents/{document_id}")
async def delete_document(document_id: uuid.UUID, session: Session = Depends(get_session)):
    """Delete document and its chunks"""
    document = session.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    try:
        # Delete file
        if os.path.exists(document.file_path):
            os.remove(document.file_path)
        
        # Delete chunks
        chunks = session.exec(select(DocumentChunk).where(DocumentChunk.document_id == document_id)).all()
        for chunk in chunks:
            session.delete(chunk)
        
        # Delete document
        session.delete(document)
        session.commit()
        
        return {"message": "Document deleted successfully"}
        
    except Exception as e:
        logger.error(f"Error deleting document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/documents/{document_id}/chunks", response_model=List[DocumentChunkRead])
async def get_document_chunks(
    document_id: uuid.UUID,
    skip: int = 0,
    limit: int = 100,
    session: Session = Depends(get_session)
):
    """Get chunks for a specific document with pagination"""
    # Verify document exists
    document = session.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Query chunks with proper column references
    query = select(DocumentChunk).where(DocumentChunk.document_id == document_id)
    query = query.offset(skip).limit(limit).order_by(DocumentChunk.chunk_index)
    chunks = session.exec(query).all()
    
    return chunks


# Query and Search Endpoints

@app.post("/search", response_model=QueryResponse)
async def search_documents(request: QueryRequest, session: Session = Depends(get_session)):
    """Search documents using semantic search"""
    start_time = time.time()
    
    try:
        # Build query for chunks
        query = select(DocumentChunk, Document.filename).join(Document)
        
        if request.document_ids:
            query = query.where(DocumentChunk.document_id.in_(request.document_ids))
        
        # Only search in completed documents
        query = query.where(Document.status == ProcessingStatus.COMPLETED)
        
        results = session.exec(query).all()
        
        # Prepare chunks for semantic search
        chunks_data = []
        for chunk, filename in results:
            chunks_data.append({
                'id': chunk.id,
                'document_id': chunk.document_id,
                'document_filename': filename,
                'content': chunk.content,
                'chunk_index': chunk.chunk_index,
                'page_number': chunk.page_number
            })
        
        # Perform semantic search
        search_results = ollama_service.semantic_search(request.query, chunks_data, request.limit)
        
        processing_time = int((time.time() - start_time) * 1000)
        
        return QueryResponse(
            query=request.query,
            results=search_results,
            total_results=len(search_results),
            processing_time_ms=processing_time
        )
        
    except Exception as e:
        logger.error(f"Error in search: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/chat", response_model=ChatResponse)
async def chat_with_documents(request: ChatRequest, session: Session = Depends(get_session)):
    """Chat with documents using Ollama"""
    start_time = time.time()
    
    try:
        # First, search for relevant content
        search_request = QueryRequest(
            query=request.message,
            document_ids=request.document_ids,
            limit=request.context_limit
        )
        
        search_response = await search_documents(search_request, session)
        context_chunks = search_response.results
        
        # Generate response using Ollama
        response_text, ollama_time = ollama_service.chat_with_documents(
            request.message,
            context_chunks,
            request.model
        )
        
        processing_time = int((time.time() - start_time) * 1000)
        
        return ChatResponse(
           message=request.message,
            response=response_text,
            context_used=context_chunks,
            model_used=request.model or settings.ollama_model,
            processing_time_ms=processing_time
        )
        
    except Exception as e:
        logger.error(f"Error in chat: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Ollama Management Endpoints

@app.get("/ollama/models")
async def get_ollama_models():
    """Get available Ollama models"""
    return {
        "models": ollama_service.get_available_models(),
        "default_model": settings.ollama_model
    }


@app.post("/ollama/pull/{model_name}")
async def pull_ollama_model(model_name: str):
    """Pull a new Ollama model"""
    try:
        success = ollama_service.ensure_model_available(model_name)
        if success:
            return {"message": f"Model {model_name} is now available"}
        else:
            raise HTTPException(status_code=500, detail=f"Failed to pull model {model_name}")
    except Exception as e:
        logger.error(f"Error pulling model: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)
