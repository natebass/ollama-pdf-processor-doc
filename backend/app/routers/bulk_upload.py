from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from sqlmodel import Session
from typing import List
import os
import shutil
import uuid
import time
import logging
from datetime import datetime

from app.core.config import settings
from app.core.database import get_session
from app.models.models import (
    Document, DocumentCreate,
    ProcessingStatus,
    BulkUploadResult, BulkUploadResponse
)
from app.services.pdf_processor import PDFProcessor

# Configure logging
logger = logging.getLogger(__name__)

# Initialize services
pdf_processor = PDFProcessor()

# Create router
router = APIRouter(
    prefix="/bulk-upload",
    tags=["Bulk Upload"],
    responses={404: {"description": "Not found"}},
)


async def process_document_background_bulk(document_id: uuid.UUID, file_path: str):
    """Background task to process uploaded PDF (bulk version)"""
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
            # Import here to avoid circular imports
            from app.models.models import DocumentChunk
            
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


@router.post("/documents", response_model=BulkUploadResponse)
async def bulk_upload_documents(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(..., max_length=25),
    session: Session = Depends(get_session)
):
    """
    Upload up to 25 PDF documents at once
    
    This endpoint allows you to upload multiple PDF files simultaneously.
    Each file will be validated, saved, and scheduled for background processing.
    
    Limitations:
    - Maximum 25 files per request
    - Each file must be a PDF
    - Each file must be under the configured size limit
    """
    start_time = time.time()
    
    # Validate number of files
    if len(files) > 25:
        raise HTTPException(
            status_code=400, 
            detail=f"Too many files. Maximum 25 files allowed, received {len(files)}"
        )
    
    if len(files) == 0:
        raise HTTPException(
            status_code=400,
            detail="No files provided"
        )
    
    results = []
    successful_uploads = 0
    failed_uploads = 0
    skipped_files = 0
    
    for file in files:
        try:
            # Validate file type
            if not file.filename.lower().endswith('.pdf'):
                result = BulkUploadResult(
                    filename="",
                    original_filename=file.filename,
                    status="failed",
                    error_message="Only PDF files are allowed"
                )
                results.append(result)
                failed_uploads += 1
                continue
            
            # Validate file size
            if file.size and file.size > settings.max_file_size_mb * 1024 * 1024:
                result = BulkUploadResult(
                    filename="",
                    original_filename=file.filename,
                    status="failed",
                    error_message=f"File size exceeds maximum limit of {settings.max_file_size_mb}MB",
                    file_size=file.size
                )
                results.append(result)
                failed_uploads += 1
                continue
            
            # Check for duplicate filename in this batch
            original_names = [r.original_filename for r in results if r.status == "success"]
            if file.filename in original_names:
                result = BulkUploadResult(
                    filename="",
                    original_filename=file.filename,
                    status="skipped",
                    error_message="Duplicate filename in batch"
                )
                results.append(result)
                skipped_files += 1
                continue
            
            # Generate unique filename
            file_id = str(uuid.uuid4())
            filename = f"{file_id}.pdf"
            file_path = os.path.join(settings.upload_dir, filename)
            
            # Save file
            with open(file_path, "wb") as buffer:
                # Reset file pointer to beginning
                await file.seek(0)
                shutil.copyfileobj(file.file, buffer)
            
            # Create document record
            document_data = DocumentCreate(
                filename=filename,
                original_filename=file.filename,
                file_path=file_path,
                file_size=file.size,
                status=ProcessingStatus.PENDING
            )
            
            document = Document.from_orm(document_data)
            session.add(document)
            session.commit()
            session.refresh(document)
            
            # Schedule background processing
            background_tasks.add_task(process_document_background_bulk, document.id, file_path)
            
            # Create success result
            result = BulkUploadResult(
                filename=filename,
                original_filename=file.filename,
                status="success",
                document_id=document.id,
                file_size=file.size
            )
            results.append(result)
            successful_uploads += 1
            
        except Exception as e:
            logger.error(f"Error processing file {file.filename}: {e}")
            result = BulkUploadResult(
                filename="",
                original_filename=file.filename,
                status="failed",
                error_message=str(e),
                file_size=getattr(file, 'size', None)
            )
            results.append(result)
            failed_uploads += 1
    
    processing_time = int((time.time() - start_time) * 1000)
    
    # Generate summary message
    if successful_uploads == len(files):
        message = f"All {successful_uploads} files uploaded successfully"
    elif successful_uploads > 0:
        message = f"{successful_uploads} files uploaded successfully, {failed_uploads} failed"
        if skipped_files > 0:
            message += f", {skipped_files} skipped"
    else:
        message = "No files were uploaded successfully"
    
    return BulkUploadResponse(
        total_files=len(files),
        successful_uploads=successful_uploads,
        failed_uploads=failed_uploads,
        skipped_files=skipped_files,
        results=results,
        processing_time_ms=processing_time,
        message=message
    )


@router.get("/status")
async def bulk_upload_status():
    """
    Get information about bulk upload capabilities and limits
    """
    return {
        "max_files_per_request": 25,
        "max_file_size_mb": settings.max_file_size_mb,
        "allowed_file_types": ["pdf"],
        "upload_directory": settings.upload_dir,
        "background_processing": True
    }
