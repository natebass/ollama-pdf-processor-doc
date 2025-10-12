#!/usr/bin/env python3
"""
JSON to CSV Converter for Bulk Chat Responses

This script converts the JSON response from the bulk chat endpoint to CSV format.
It extracts individual document results and creates a structured CSV file.

Usage:
    python scripts/json_to_csv.py "C:\\path\\to\\response.json"
    python scripts/json_to_csv.py "C:\\path\\to\\response.json" --output "custom_output.csv"
"""

import json
import csv
import sys
import os
import argparse
from datetime import datetime
from pathlib import Path


def load_json_response(file_path):
    """Load and parse the JSON response file"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data
    except FileNotFoundError:
        print(f"❌ Error: File not found: {file_path}")
        return None
    except json.JSONDecodeError as e:
        print(f"❌ Error: Invalid JSON format: {e}")
        return None
    except Exception as e:
        print(f"❌ Error reading file: {e}")
        return None


def extract_individual_results(json_data):
    """Extract individual document results from the JSON response"""
    individual_results = []
    
    # Check if this is a bulk chat response
    if 'individual_results' in json_data:
        for result in json_data['individual_results']:
            row = {
                'document_id': result.get('document_id', ''),
                'document_filename': result.get('document_filename', ''),
                'student_name': result.get('student_name', '') or 'Not specified',
                'question': result.get('question', ''),
                'response': result.get('response', ''),
                'processing_time_ms': result.get('processing_time_ms', 0),
                'success': result.get('success', False),
                'error_message': result.get('error_message', '') or ''
            }
            individual_results.append(row)
    
    return individual_results


def extract_summary_info(json_data):
    """Extract summary information from the JSON response"""
    summary_info = {}
    
    if 'question_asked' in json_data:
        summary_info = {
            'question_asked': json_data.get('question_asked', ''),
            'total_documents': json_data.get('total_documents', 0),
            'processed_documents': json_data.get('processed_documents', 0),
            'failed_documents': json_data.get('failed_documents', 0),
            'comprehensive_summary': json_data.get('comprehensive_summary', ''),
            'total_processing_time_ms': json_data.get('total_processing_time_ms', 0)
        }
    
    return summary_info


def write_to_csv(individual_results, summary_info, output_file):
    """Write the extracted data to CSV file"""
    try:
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            if not individual_results:
                print("❌ No individual results found in the JSON data")
                return False
            
            # Define CSV headers
            fieldnames = [
                'document_id',
                'document_filename',
                'student_name',
                'question',
                'response',
                'processing_time_ms',
                'success',
                'error_message'
            ]
            
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            # Write individual results
            for result in individual_results:
                writer.writerow(result)
            
        print(f"✅ Successfully created CSV file: {output_file}")
        print(f"📊 Exported {len(individual_results)} document results")
        
        # Create summary file if summary info exists
        if summary_info:
            summary_file = output_file.replace('.csv', '_summary.txt')
            write_summary_file(summary_info, summary_file)
        
        return True
        
    except Exception as e:
        print(f"❌ Error writing CSV file: {e}")
        return False


def write_summary_file(summary_info, summary_file):
    """Write summary information to a text file"""
    try:
        with open(summary_file, 'w', encoding='utf-8') as f:
            f.write("BULK CHAT ANALYSIS SUMMARY\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"Question Asked: {summary_info.get('question_asked', 'N/A')}\n")
            f.write(f"Total Documents: {summary_info.get('total_documents', 0)}\n")
            f.write(f"Processed Successfully: {summary_info.get('processed_documents', 0)}\n")
            f.write(f"Failed: {summary_info.get('failed_documents', 0)}\n")
            f.write(f"Total Processing Time: {summary_info.get('total_processing_time_ms', 0)} ms\n\n")
            
            if summary_info.get('comprehensive_summary'):
                f.write("COMPREHENSIVE SUMMARY:\n")
                f.write("-" * 30 + "\n")
                f.write(summary_info['comprehensive_summary'])
                f.write("\n")
        
        print(f"📄 Summary saved to: {summary_file}")
        
    except Exception as e:
        print(f"❌ Error writing summary file: {e}")


def main():
    """
    Main entry point for the JSON to CSV converter script.

    This function parses command-line arguments to convert a bulk chat JSON response
    into a CSV file. It handles input and output file paths, loads and validates the
    JSON data, extracts individual results and summary information, and writes the
    output to a CSV file. The function provides informative console output throughout
    the process and exits with an error code if any step fails.

    Command-line Arguments:
        input_file (str): Path to the input JSON file.
        --output, -o (str, optional): Output CSV filename. If not provided, an
            auto-generated filename is used.

    Example usage:
        python scripts/json_to_csv.py "C:\\Users\\Shawn\\Downloads\\response.json"
        python scripts/json_to_csv.py "C:\\Users\\Shawn\\Downloads\\response.json" --output "results.csv"
    """
    parser = argparse.ArgumentParser(
        description='Convert bulk chat JSON response to CSV format',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python scripts/json_to_csv.py "C:\\Users\\Shawn\\Downloads\\response.json"
    python scripts/json_to_csv.py "C:\\Users\\Shawn\\Downloads\\response.json" --output "results.csv"
        """
    )

    parser.add_argument('input_file', help='Path to the input JSON file')
    parser.add_argument('--output', '-o', help='Output CSV filename (default: auto-generated)')

    args = parser.parse_args()

    input_file = args.input_file

    # Generate output filename if not provided
    if args.output:
        output_file = args.output
    else:
        # Create output filename based on input filename
        input_path = Path(input_file)
        output_file = f"{input_path.stem}_converted_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    print("=" * 60)
    print("JSON to CSV Converter for Bulk Chat Responses")
    print("=" * 60)
    print(f"📁 Input file: {input_file}")
    print(f"📄 Output file: {output_file}")
    print()

    # Load JSON data
    print("Loading JSON data...")
    json_data = load_json_response(input_file)
    if not json_data:
        sys.exit(1)

    # Extract data
    print("Extracting individual results...")
    individual_results = extract_individual_results(json_data)

    print("Extracting summary information...")
    summary_info = extract_summary_info(json_data)

    if not individual_results:
        print("❌ No individual results found. This might not be a bulk chat response.")
        print("Expected JSON structure with 'individual_results' array.")
        sys.exit(1)

    # Write to CSV
    print("Writing to CSV...")
    success = write_to_csv(individual_results, summary_info, output_file)

    if success:
        print("\n" + "=" * 60)
        print("✅ Conversion completed successfully!")
        print(f"📊 Results: {output_file}")
        if summary_info:
            summary_file = output_file.replace('.csv', '_summary.txt')
            print(f"📄 Summary: {summary_file}")
        print("=" * 60)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
