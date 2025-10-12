-- Create extension for UUID generation
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create extension for vector operations (if using pgvector in future)
-- CREATE EXTENSION IF NOT EXISTS vector;

-- Grant necessary permissions
GRANT ALL PRIVILEGES ON DATABASE postgres TO postgres;

-- Create schema for the application
CREATE SCHEMA IF NOT EXISTS ollama_pdf;
GRANT ALL ON SCHEMA ollama_pdf TO postgres;
