from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from typing import List
import time
import logging
from uuid import UUID

from app.core.database import get_session
from app.models.models import (
    Document, DocumentChunk, ProcessingStatus,
    DocumentNextSteps, ComprehensiveNextStepsResponse,
    QueryResult, ChatRequest,
    BulkChatRequest, BulkChatResponse, DocumentChatResult
)
from app.services.ollama_service import OllamaService

# Configure logging
logger = logging.getLogger(__name__)

# Initialize services
ollama_service = OllamaService()

# Create router
router = APIRouter(
    prefix="/analysis",
    tags=["Analysis"],
    responses={404: {"description": "Not found"}},
)


async def get_document_chunks_as_context(document_id: UUID, session: Session) -> List[QueryResult]:
    """Get all chunks for a document formatted as QueryResult objects"""
    # Get document info
    document = session.get(Document, document_id)
    if not document:
        return []
    
    # Get chunks
    query = select(DocumentChunk).where(DocumentChunk.document_id == document_id)
    query = query.order_by(DocumentChunk.chunk_index)
    chunks = session.exec(query).all()
    
    # Convert to QueryResult format
    context_chunks = []
    for chunk in chunks:
        query_result = QueryResult(
            id=chunk.id,
            document_id=chunk.document_id,
            document_filename=document.original_filename,
            content=chunk.content,
            chunk_index=chunk.chunk_index,
            page_number=chunk.page_number,
            relevance_score=1.0  # All chunks are relevant in this context
        )
        context_chunks.append(query_result)
    
    return context_chunks


async def ask_document_next_steps(document: Document, session: Session) -> DocumentNextSteps:
    """Ask a single document about its next steps"""
    start_time = time.time()
    question = "what are the next steps in this document"
    
    try:
        # Get document chunks as context
        context_chunks = await get_document_chunks_as_context(document.id, session)
        
        if not context_chunks:
            processing_time = int((time.time() - start_time) * 1000)
            return DocumentNextSteps(
                document_id=document.id,
                document_filename=document.original_filename,
                student_name=document.student_name,
                next_steps="Error: No processed content found for this document",
                processing_time_ms=processing_time
            )
        
        # Use the Ollama service to get the response
        response_text, ai_processing_time = ollama_service.chat_with_documents(
            question,
            context_chunks
        )
        
        total_processing_time = int((time.time() - start_time) * 1000)
        
        return DocumentNextSteps(
            document_id=document.id,
            document_filename=document.original_filename,
            student_name=document.student_name,
            next_steps=response_text,
            processing_time_ms=total_processing_time
        )
        
    except Exception as e:
        processing_time = int((time.time() - start_time) * 1000)
        logger.error(f"Error processing document {document.id}: {e}")
        return DocumentNextSteps(
            document_id=document.id,
            document_filename=document.original_filename,
            student_name=document.student_name,
            next_steps=f"Error processing document: {str(e)}",
            processing_time_ms=processing_time
        )


def create_comprehensive_summary(individual_results: List[DocumentNextSteps]) -> str:
    """Create a comprehensive summary from all individual next steps"""
    successful_results = [r for r in individual_results if not r.next_steps.startswith("Error")]
    
    if not successful_results:
        return "No successful document analyses were completed. Please check the individual error messages."
    
    # Build context from all successful next steps
    context_parts = []
    for result in successful_results:
        student_info = f" (Student: {result.student_name})" if result.student_name else ""
        context_parts.append(
            f"Document: {result.document_filename}{student_info}\n"
            f"Next Steps: {result.next_steps}\n"
        )
    
    context = "\n---\n".join(context_parts)
    
    # Use Ollama to create a comprehensive summary
    summary_prompt = f"""Based on the following individual next steps from multiple documents, please provide a comprehensive summary of all the next steps that need to be taken. Group similar steps together and prioritize them logically.

Individual Document Next Steps:
{context}

Please provide a comprehensive summary of next steps:"""
    
    try:
        comprehensive_summary, _ = ollama_service.generate_response(summary_prompt)
        return comprehensive_summary
    except Exception as e:
        logger.error(f"Error creating comprehensive summary: {e}")
        # Fallback to a simple concatenation
        summary = "Comprehensive Next Steps Summary:\n\n"
        for i, result in enumerate(successful_results, 1):
            student_info = f" (Student: {result.student_name})" if result.student_name else ""
            summary += f"{i}. From {result.document_filename}{student_info}:\n{result.next_steps}\n\n"
        return summary


async def ask_document_question(document: Document, question: str, session: Session) -> DocumentChatResult:
    """Ask a single document a specific question"""
    start_time = time.time()
    
    try:
        # Get document chunks as context
        context_chunks = await get_document_chunks_as_context(document.id, session)
        
        if not context_chunks:
            processing_time = int((time.time() - start_time) * 1000)
            return DocumentChatResult(
                document_id=document.id,
                document_filename=document.original_filename,
                student_name=document.student_name,
                question=question,
                response="Error: No processed content found for this document",
                processing_time_ms=processing_time,
                success=False,
                error_message="No processed content found"
            )
        
        # Use the Ollama service to get the response
        response_text, ai_processing_time = ollama_service.chat_with_documents(
            question,
            context_chunks
        )
        
        total_processing_time = int((time.time() - start_time) * 1000)
        
        return DocumentChatResult(
            document_id=document.id,
            document_filename=document.original_filename,
            student_name=document.student_name,
            question=question,
            response=response_text,
            processing_time_ms=total_processing_time,
            success=True
        )
        
    except Exception as e:
        processing_time = int((time.time() - start_time) * 1000)
        logger.error(f"Error processing document {document.id} with question '{question}': {e}")
        return DocumentChatResult(
            document_id=document.id,
            document_filename=document.original_filename,
            student_name=document.student_name,
            question=question,
            response=f"Error processing document: {str(e)}",
            processing_time_ms=processing_time,
            success=False,
            error_message=str(e)
        )


def create_bulk_chat_summary(question: str, individual_results: List[DocumentChatResult]) -> str:
    """Create a comprehensive summary from all individual chat responses"""
    successful_results = [r for r in individual_results if r.success]
    
    if not successful_results:
        return "No successful document analyses were completed. Please check the individual error messages."
    
    # Build context from all successful responses
    context_parts = []
    for result in successful_results:
        student_info = f" (Student: {result.student_name})" if result.student_name else ""
        context_parts.append(
            f"Document: {result.document_filename}{student_info}\n"
            f"Question: {result.question}\n"
            f"Response: {result.response}\n"
        )
    
    context = "\n---\n".join(context_parts)
    
    # Use Ollama to create a comprehensive summary
    summary_prompt = f"""Based on the following individual responses from multiple documents to the question "{question}", please provide a comprehensive summary that synthesizes all the information. Group similar themes together and provide an overall analysis.

Individual Document Responses:
{context}

Please provide a comprehensive summary:"""
    
    try:
        comprehensive_summary, _ = ollama_service.generate_response(summary_prompt)
        return comprehensive_summary
    except Exception as e:
        logger.error(f"Error creating comprehensive summary: {e}")
        # Fallback to a simple concatenation
        summary = f"Comprehensive Summary for Question: '{question}'\n\n"
        for i, result in enumerate(successful_results, 1):
            student_info = f" (Student: {result.student_name})" if result.student_name else ""
            summary += f"{i}. From {result.document_filename}{student_info}:\n{result.response}\n\n"
        return summary


@router.post("/bulk-chat", response_model=BulkChatResponse)
async def bulk_chat_with_documents(
    request: BulkChatRequest,
    session: Session = Depends(get_session)
):
    """
    Ask a question to multiple documents and get individual responses plus an optional summary
    
    This endpoint:
    1. Takes a question and optional list of document IDs
    2. If no document IDs provided, uses all completed documents
    3. Asks the question to each document individually
    4. Optionally creates a comprehensive summary from all responses
    5. Includes student names in results when available
    
    Request body:
    {
        "question": "What are the main findings in this document?",
        "document_ids": ["uuid1", "uuid2"],  // Optional - if omitted, uses all completed docs
        "include_summary": true  // Optional - whether to generate comprehensive summary
    }
    """
    overall_start_time = time.time()
    
    try:
        # Get documents to process
        if request.document_ids:
            # Use specific document IDs
            query = select(Document).where(
                Document.id.in_(request.document_ids),
                Document.status == ProcessingStatus.COMPLETED
            )
            documents = session.exec(query).all()
            
            # Check if any requested documents weren't found
            found_ids = {doc.id for doc in documents}
            missing_ids = set(request.document_ids) - found_ids
            if missing_ids:
                logger.warning(f"Some requested documents not found or not completed: {missing_ids}")
        else:
            # Use all completed documents
            query = select(Document).where(Document.status == ProcessingStatus.COMPLETED)
            documents = session.exec(query).all()
        
        if not documents:
            raise HTTPException(
                status_code=404, 
                detail="No completed documents found matching the criteria"
            )
        
        logger.info(f"Processing {len(documents)} documents for bulk chat with question: '{request.question}'")
        
        # Process each document
        individual_results = []
        processed_count = 0
        failed_count = 0
        
        for document in documents:
            logger.info(f"Processing document: {document.original_filename}")
            
            result = await ask_document_question(document, request.question, session)
            individual_results.append(result)
            
            if result.success:
                processed_count += 1
            else:
                failed_count += 1
        
        # Create comprehensive summary if requested
        comprehensive_summary = None
        if request.include_summary:
            logger.info("Creating comprehensive summary...")
            comprehensive_summary = create_bulk_chat_summary(request.question, individual_results)
        
        total_processing_time = int((time.time() - overall_start_time) * 1000)
        
        return BulkChatResponse(
            question_asked=request.question,
            total_documents=len(documents),
            processed_documents=processed_count,
            failed_documents=failed_count,
            individual_results=individual_results,
            comprehensive_summary=comprehensive_summary,
            total_processing_time_ms=total_processing_time
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in bulk chat: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/next-steps-comprehensive", response_model=ComprehensiveNextStepsResponse)
async def get_comprehensive_next_steps(session: Session = Depends(get_session)):
    """
    Analyze all completed documents to extract next steps and provide a comprehensive summary
    
    This endpoint:
    1. Finds all completed documents in the database
    2. Asks each document "what are the next steps in this document"
    3. Collects all responses including student names
    4. Creates a comprehensive summary of all next steps
    """
    overall_start_time = time.time()
    
    try:
        # Get all completed documents
        query = select(Document).where(Document.status == ProcessingStatus.COMPLETED)
        documents = session.exec(query).all()
        
        if not documents:
            raise HTTPException(
                status_code=404, 
                detail="No completed documents found in the database"
            )
        
        logger.info(f"Processing {len(documents)} documents for next steps analysis")
        
        # Process each document
        individual_results = []
        processed_count = 0
        failed_count = 0
        
        for document in documents:
            logger.info(f"Processing document: {document.original_filename}")
            
            result = await ask_document_next_steps(document, session)
            individual_results.append(result)
            
            if result.next_steps.startswith("Error"):
                failed_count += 1
            else:
                processed_count += 1
        
        # Create comprehensive summary
        logger.info("Creating comprehensive summary...")
        comprehensive_summary = create_comprehensive_summary(individual_results)
        
        total_processing_time = int((time.time() - overall_start_time) * 1000)
        
        return ComprehensiveNextStepsResponse(
            total_documents=len(documents),
            processed_documents=processed_count,
            failed_documents=failed_count,
            individual_results=individual_results,
            comprehensive_summary=comprehensive_summary,
            total_processing_time_ms=total_processing_time,
            question_asked="what are the next steps in this document"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in comprehensive next steps analysis: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/next-steps/{document_id}", response_model=DocumentNextSteps)
async def get_document_next_steps(
    document_id: UUID, 
    session: Session = Depends(get_session)
):
    """
    Get next steps for a specific document
    """
    # Verify document exists and is completed
    document = session.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    if document.status != ProcessingStatus.COMPLETED:
        raise HTTPException(
            status_code=400, 
            detail=f"Document is not ready for analysis. Status: {document.status}"
        )
    
    return await ask_document_next_steps(document, session)


@router.get("/documents-status")
async def get_documents_analysis_status(session: Session = Depends(get_session)):
    """
    Get status of documents available for next steps analysis
    """
    # Count documents by status
    total_query = select(Document)
    total_documents = len(session.exec(total_query).all())
    
    completed_query = select(Document).where(Document.status == ProcessingStatus.COMPLETED)
    completed_documents = session.exec(completed_query).all()
    completed_count = len(completed_documents)
    
    pending_query = select(Document).where(Document.status == ProcessingStatus.PENDING)
    pending_count = len(session.exec(pending_query).all())
    
    processing_query = select(Document).where(Document.status == ProcessingStatus.PROCESSING)
    processing_count = len(session.exec(processing_query).all())
    
    failed_query = select(Document).where(Document.status == ProcessingStatus.FAILED)
    failed_count = len(session.exec(failed_query).all())
    
    # Get student names from completed documents
    student_names = [doc.student_name for doc in completed_documents if doc.student_name]
    unique_students = list(set(student_names))
    
    return {
        "total_documents": total_documents,
        "completed_documents": completed_count,
        "pending_documents": pending_count,
        "processing_documents": processing_count,
        "failed_documents": failed_count,
        "documents_ready_for_analysis": completed_count,
        "unique_students": unique_students,
        "analysis_available": completed_count > 0
    }
