#!/usr/bin/env python3
"""
Database Migration Script: Add student_name column

This script adds the student_name column to the existing documents table.
Run this before using the new endpoints that require the student_name field.

Usage:
    python scripts/migrate_add_student_name.py
"""

import sys
import os
from sqlalchemy import text

# Add the parent directory to sys.path to import our app modules  
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import engine
from app.core.config import settings


def check_column_exists(table_name: str, column_name: str) -> bool:
    """Check if a column exists in a table"""
    query = text("""
        SELECT EXISTS (
            SELECT 1 
            FROM information_schema.columns 
            WHERE table_name = :table_name 
            AND column_name = :column_name
        );
    """)
    
    with engine.connect() as conn:
        result = conn.execute(query, {"table_name": table_name, "column_name": column_name})
        return result.scalar()


def add_student_name_column():
    """Add student_name column to documents table"""
    if check_column_exists("documents", "student_name"):
        print("✓ Column 'student_name' already exists in documents table")
        return True
    
    try:
        print("Adding 'student_name' column to documents table...")
        
        # Add the column with NULL default
        alter_query = text("""
            ALTER TABLE documents 
            ADD COLUMN student_name VARCHAR NULL;
        """)
        
        with engine.connect() as conn:
            conn.execute(alter_query)
            conn.commit()
        
        print("✓ Successfully added 'student_name' column to documents table")
        return True
        
    except Exception as e:
        print(f"✗ Error adding column: {e}")
        return False


def test_connection():
    """Test database connection"""
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version();"))
            version = result.scalar()
            print(f"✓ Database connected successfully")
            print(f"  PostgreSQL version: {version}")
            return True
    except Exception as e:
        print(f"✗ Database connection failed: {e}")
        print(f"  Database URL: {settings.database_url}")
        return False


def main():
    print("=" * 60)
    print("Database Migration: Add student_name column")
    print("=" * 60)
    
    # Test connection first
    if not test_connection():
        print("\nMigration failed due to database connection issues.")
        print("Please ensure:")
        print("1. PostgreSQL is running")
        print("2. Database credentials are correct")
        print("3. Database exists")
        sys.exit(1)
    
    # Check current schema
    print(f"\nChecking current database schema...")
    
    # Add the column
    if add_student_name_column():
        print(f"\n✅ Migration completed successfully!")
        print(f"\nThe documents table now has the 'student_name' column.")
        print(f"Existing documents will have student_name = NULL.")
        print(f"New documents can optionally include a student name.")
    else:
        print(f"\n❌ Migration failed!")
        sys.exit(1)
    
    print(f"\n" + "=" * 60)


if __name__ == "__main__":
    main()
