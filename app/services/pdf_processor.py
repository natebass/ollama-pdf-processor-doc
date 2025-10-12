import PyPDF2
import os
import logging
from typing import List, Tuple, Dict, Any
from pathlib import Path
from datetime import datetime
from uuid import UUID

from app.core.config import settings
from app.models.models import Document, DocumentChunk, ProcessingStatus

logger = logging.getLogger(__name__)


class PDFProcessor:
    """Service for processing PDF files"""
    
    def __init__(self):
        self.chunk_size = settings.chunk_size
        self.chunk_overlap = settings.chunk_overlap
    
    def extract_text_from_pdf(self, file_path: str) -> Tuple[str, int, Dict[str, Any]]:
        """
        Extract text from PDF file
        
        Args:
            file_path: Path to the PDF file
            
        Returns:
            Tuple of (extracted_text, page_count, metadata)
        """
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                page_count = len(pdf_reader.pages)
                
                # Extract metadata
                metadata = {}
                if pdf_reader.metadata:
                    metadata = {
                        'title': pdf_reader.metadata.get('/Title', ''),
                        'author': pdf_reader.metadata.get('/Author', ''),
                        'subject': pdf_reader.metadata.get('/Subject', ''),
                        'creator': pdf_reader.metadata.get('/Creator', ''),
                        'producer': pdf_reader.metadata.get('/Producer', ''),
                        'creation_date': str(pdf_reader.metadata.get('/CreationDate', '')),
                        'modification_date': str(pdf_reader.metadata.get('/ModDate', ''))
                    }
                
                # Extract text from all pages
                full_text = ""
                for page_num, page in enumerate(pdf_reader.pages, 1):
                    try:
                        page_text = page.extract_text()
                        if page_text.strip():  # Only add non-empty pages
                            full_text += f"\\n\\n--- Page {page_num} ---\\n\\n{page_text}"
                    except Exception as e:
                        logger.warning(f"Error extracting text from page {page_num}: {e}")
                        continue
                
                return full_text.strip(), page_count, metadata
                
        except Exception as e:
            logger.error(f"Error processing PDF {file_path}: {e}")
            raise Exception(f"Failed to process PDF: {str(e)}")
    
    def chunk_text(self, text: str, page_mapping: Dict[int, int] = None) -> List[Dict[str, Any]]:
        """
        Split text into chunks for processing
        
        Args:
            text: Full text to chunk
            page_mapping: Optional mapping of character positions to page numbers
            
        Returns:
            List of chunk dictionaries
        """
        if not text.strip():
            return []
        
        chunks = []
        start = 0
        chunk_index = 0
        
        while start < len(text):
            # Calculate end position
            end = start + self.chunk_size
            
            # If this isn't the last chunk, try to break at a natural boundary
            if end < len(text):
                # Look for the last sentence ending within the chunk
                last_period = text.rfind('.', start, end)
                last_newline = text.rfind('\\n', start, end)
                last_space = text.rfind(' ', start, end)
                
                # Choose the best break point
                break_point = max(last_period, last_newline, last_space)
                if break_point > start:
                    end = break_point + 1
            
            chunk_text = text[start:end].strip()
            
            if chunk_text:  # Only create non-empty chunks
                # Estimate page number (simple heuristic)
                page_number = self._estimate_page_number(start, text)
                
                chunk_data = {
                    'content': chunk_text,
                    'chunk_index': chunk_index,
                    'page_number': page_number,
                    'start_char': start,
                    'end_char': end,
                    'chunk_type': 'text',
                    'metadata': {
                        'length': len(chunk_text),
                        'word_count': len(chunk_text.split())
                    }
                }
                
                chunks.append(chunk_data)
                chunk_index += 1
            
            # Move start position with overlap
            start = max(start + 1, end - self.chunk_overlap)
        
        logger.info(f"Created {len(chunks)} chunks from text")
        return chunks
    
    def _estimate_page_number(self, char_position: int, full_text: str) -> int:
        """
        Estimate page number based on character position
        Simple heuristic based on page markers in text
        """
        # Look for page markers before the current position
        text_before = full_text[:char_position]
        page_markers = text_before.count('--- Page ')
        return max(1, page_markers)
    
    def process_pdf_file(self, file_path: str, document_id: UUID) -> Tuple[bool, str, List[Dict[str, Any]]]:
        """
        Process a PDF file completely
        
        Args:
            file_path: Path to the PDF file
            document_id: UUID of the document record
            
        Returns:
            Tuple of (success, error_message, chunk_data_list)
        """
        try:
            # Extract text and metadata
            logger.info(f"Processing PDF: {file_path}")
            full_text, page_count, metadata = self.extract_text_from_pdf(file_path)
            
            if not full_text.strip():
                return False, "No extractable text found in PDF", []
            
            # Create chunks
            chunks_data = self.chunk_text(full_text)
            
            # Add document_id to each chunk
            for chunk_data in chunks_data:
                chunk_data['document_id'] = document_id
            
            logger.info(f"Successfully processed PDF: {len(chunks_data)} chunks created")
            return True, "", chunks_data
            
        except Exception as e:
            error_msg = f"Error processing PDF {file_path}: {str(e)}"
            logger.error(error_msg)
            return False, error_msg, []
    
    def validate_pdf_file(self, file_path: str) -> Tuple[bool, str]:
        """
        Validate if file is a valid PDF
        
        Args:
            file_path: Path to the file
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        try:
            if not os.path.exists(file_path):
                return False, "File does not exist"
            
            # Check file extension
            if not file_path.lower().endswith('.pdf'):
                return False, "File is not a PDF"
            
            # Try to open with PyPDF2
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                page_count = len(pdf_reader.pages)
                
                if page_count == 0:
                    return False, "PDF has no pages"
            
            return True, ""
            
        except Exception as e:
            return False, f"Invalid PDF file: {str(e)}"
    
    def get_pdf_info(self, file_path: str) -> Dict[str, Any]:
        """
        Get basic information about PDF file
        
        Args:
            file_path: Path to the PDF file
            
        Returns:
            Dictionary with PDF information
        """
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                
                return {
                    'page_count': len(pdf_reader.pages),
                    'file_size': os.path.getsize(file_path),
                    'is_encrypted': pdf_reader.is_encrypted,
                    'metadata': dict(pdf_reader.metadata) if pdf_reader.metadata else {}
                }
        except Exception as e:
            logger.error(f"Error getting PDF info for {file_path}: {e}")
            return {}
