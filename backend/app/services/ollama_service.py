import ollama
import logging
import time
from typing import List, Dict, Any, Optional, Tuple
from uuid import UUID

from app.core.config import settings
from app.models.models import QueryResult, ChatResponse

logger = logging.getLogger(__name__)


class OllamaService:
    """Service for interacting with Ollama for document querying and chat"""
    
    def __init__(self):
        self.base_url = settings.ollama_base_url
        self.default_model = settings.ollama_model
        self.client = ollama.Client(host=self.base_url)
    
    def test_connection(self) -> Tuple[bool, str]:
        """
        Test connection to Ollama service
        
        Returns:
            Tuple of (is_connected, error_message)
        """
        try:
            models = self.client.list()
            return True, f"Connected successfully. Available models: {len(models.get('models', []))}"
        except Exception as e:
            error_msg = f"Failed to connect to Ollama at {self.base_url}: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
    
    def get_available_models(self) -> List[str]:
        """
        Get list of available models from Ollama
        
        Returns:
            List of model names
        """
        try:
            response = self.client.list()
            models = response.get('models', [])
            return [model['name'] for model in models]
        except Exception as e:
            logger.error(f"Error getting available models: {e}")
            return []
    
    def ensure_model_available(self, model_name: str = None) -> bool:
        """
        Ensure the specified model is available, pull if necessary
        
        Args:
            model_name: Name of the model to check/pull
            
        Returns:
            True if model is available, False otherwise
        """
        if not model_name:
            model_name = self.default_model
        
        try:
            # Check if model exists
            available_models = self.get_available_models()
            if model_name in available_models:
                return True
            
            # Try to pull the model
            logger.info(f"Pulling model {model_name}...")
            self.client.pull(model_name)
            logger.info(f"Successfully pulled model {model_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error ensuring model {model_name} is available: {e}")
            return False
    
    def generate_embeddings(self, text: str, model: str = None) -> Optional[List[float]]:
        """
        Generate embeddings for text (if supported by model)
        
        Args:
            text: Text to generate embeddings for
            model: Model to use for embeddings
            
        Returns:
            List of embedding values or None if not supported
        """
        if not model:
            model = self.default_model
        
        try:
            # Note: This is a placeholder - Ollama's embedding support varies by model
            response = self.client.embeddings(model=model, prompt=text)
            return response.get('embedding', None)
        except Exception as e:
            logger.warning(f"Embedding generation not supported or failed: {e}")
            return None
    
    def semantic_search(self, query: str, chunks: List[Dict[str, Any]], limit: int = 10) -> List[QueryResult]:
        """
        Perform semantic search on document chunks
        
        Args:
            query: Search query
            chunks: List of document chunks with content
            limit: Maximum number of results
            
        Returns:
            List of QueryResult objects
        """
        try:
            # For now, use simple text matching as fallback
            # In a production system, you'd use proper vector embeddings
            results = []
            query_lower = query.lower()
            
            for chunk in chunks:
                content = chunk.get('content', '')
                content_lower = content.lower()
                
                # Simple relevance scoring based on keyword matches
                score = 0.0
                query_words = query_lower.split()
                
                for word in query_words:
                    if word in content_lower:
                        # Count occurrences and weight by word length
                        occurrences = content_lower.count(word)
                        score += occurrences * len(word)
                
                if score > 0:
                    # Normalize score by content length
                    normalized_score = score / len(content) if content else 0
                    
                    result = QueryResult(
                        id=chunk.get('id'),
                        document_id=chunk.get('document_id'),
                        document_filename=chunk.get('document_filename', ''),
                        content=content,
                        chunk_index=chunk.get('chunk_index', 0),
                        page_number=chunk.get('page_number', 1),
                        relevance_score=normalized_score
                    )
                    results.append(result)
            
            # Sort by relevance score and limit results
            results.sort(key=lambda x: x.relevance_score or 0, reverse=True)
            return results[:limit]
            
        except Exception as e:
            logger.error(f"Error performing semantic search: {e}")
            return []
    
    def generate_response(self, prompt: str, model: str = None, context: str = "") -> Tuple[str, int]:
        """
        Generate response using Ollama
        
        Args:
            prompt: User prompt/question
            model: Model to use for generation
            context: Additional context to include
            
        Returns:
            Tuple of (response, processing_time_ms)
        """
        if not model:
            model = self.default_model
        
        start_time = time.time()
        
        try:
            # Ensure model is available
            if not self.ensure_model_available(model):
                return "Error: Model not available", 0
            
            # Build the full prompt with context
            full_prompt = self._build_prompt_with_context(prompt, context)
            
            # Generate response
            response = self.client.generate(
                model=model,
                prompt=full_prompt,
                stream=False
            )
            
            processing_time = int((time.time() - start_time) * 1000)
            response_text = response.get('response', 'No response generated')
            
            return response_text, processing_time
            
        except Exception as e:
            processing_time = int((time.time() - start_time) * 1000)
            error_msg = f"Error generating response: {str(e)}"
            logger.error(error_msg)
            return error_msg, processing_time
    
    def chat_with_documents(
        self, 
        message: str, 
        context_chunks: List[QueryResult], 
        model: str = None
    ) -> Tuple[str, int]:
        """
        Generate chat response with document context
        
        Args:
            message: User message
            context_chunks: Relevant document chunks for context
            model: Model to use
            
        Returns:
            Tuple of (response, processing_time_ms)
        """
        # Build context from chunks
        context_parts = []
        for i, chunk in enumerate(context_chunks, 1):
            context_parts.append(
                f"Document: {chunk.document_filename} (Page {chunk.page_number})\n"
                f"Content: {chunk.content}\n"
            )
        
        context = "\n---\n".join(context_parts)
        return self.generate_response(message, model, context)
    
    def _build_prompt_with_context(self, prompt: str, context: str) -> str:
        """
        Build a complete prompt with context
        
        Args:
            prompt: User prompt
            context: Document context
            
        Returns:
            Complete prompt string
        """
        if not context.strip():
            return prompt
        
        return f"""Based on the following document content, please answer the question.
If the answer cannot be found in the provided content, please say so.

DOCUMENT CONTENT:
{context}

QUESTION: {prompt}

ANSWER:"""
    
    def summarize_document(self, content: str, model: str = None) -> Tuple[str, int]:
        """
        Generate a summary of document content
        
        Args:
            content: Document content to summarize
            model: Model to use for summarization
            
        Returns:
            Tuple of (summary, processing_time_ms)
        """
        prompt = f"""Please provide a concise summary of the following document content:

{content}

Summary:"""
        
        return self.generate_response(prompt, model)
