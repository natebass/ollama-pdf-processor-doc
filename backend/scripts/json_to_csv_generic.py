#!/usr/bin/env python3
"""
Generic JSON to CSV Converter

This script converts any JSON file to CSV format by taking all fields exactly as they are
without any modifications or filtering. It preserves the original field names and values.

Usage:
    python scripts/json_to_csv_generic.py "C:\path\to\file.json"
    python scripts/json_to_csv_generic.py "C:\path\to\file.json" --output "custom_output.csv"
"""

import json
import csv
import sys
import os
import argparse
from datetime import datetime
from pathlib import Path


def load_json_file(file_path):
    """Load and parse any JSON file"""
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


def flatten_json(data, parent_key='', sep='_'):
    """Flatten nested JSON objects"""
    items = []
    if isinstance(data, dict):
        for k, v in data.items():
            new_key = f"{parent_key}{sep}{k}" if parent_key else k
            if isinstance(v, dict):
                items.extend(flatten_json(v, new_key, sep=sep).items())
            elif isinstance(v, list):
                # Handle arrays by converting to string or flattening if they contain objects
                if v and isinstance(v[0], dict):
                    for i, item in enumerate(v):
                        items.extend(flatten_json(item, f"{new_key}{sep}{i}", sep=sep).items())
                else:
                    items.append((new_key, str(v)))
            else:
                items.append((new_key, v))
    else:
        return {parent_key: data}
    return dict(items)


def extract_tabular_data(json_data):
    """Extract data that can be converted to tabular format"""
    rows = []
    
    # Check if it's a bulk chat response with individual_results
    if isinstance(json_data, dict) and 'individual_results' in json_data:
        print("📋 Detected bulk chat response format")
        for result in json_data['individual_results']:
            flattened = flatten_json(result)
            rows.append(flattened)
    
    # Check if it's an array of objects
    elif isinstance(json_data, list):
        print("📋 Detected array format")
        for item in json_data:
            flattened = flatten_json(item)
            rows.append(flattened)
    
    # If it's a single object, treat it as one row
    elif isinstance(json_data, dict):
        print("📋 Detected single object format")
        flattened = flatten_json(json_data)
        rows.append(flattened)
    
    else:
        print("❌ Cannot convert this JSON structure to CSV")
        return []
    
    return rows


def write_to_csv(rows, output_file):
    """Write the data to CSV file"""
    if not rows:
        print("❌ No data to write")
        return False
    
    try:
        # Get all possible field names from all rows
        all_fieldnames = set()
        for row in rows:
            all_fieldnames.update(row.keys())
        
        fieldnames = sorted(list(all_fieldnames))
        
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            # Write each row, filling missing fields with empty strings
            for row in rows:
                complete_row = {}
                for field in fieldnames:
                    complete_row[field] = row.get(field, '')
                writer.writerow(complete_row)
        
        print(f"✅ Successfully created CSV file: {output_file}")
        print(f"📊 Exported {len(rows)} rows with {len(fieldnames)} columns")
        print(f"📝 Columns: {', '.join(fieldnames[:5])}{'...' if len(fieldnames) > 5 else ''}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error writing CSV file: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description='Convert any JSON file to CSV format (preserves all fields as-is)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python scripts/json_to_csv_generic.py "C:\\Users\\Shawn\\Downloads\\response.json"
    python scripts/json_to_csv_generic.py "data.json" --output "results.csv"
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
    print("Generic JSON to CSV Converter")
    print("=" * 60)
    print(f"📁 Input file: {input_file}")
    print(f"📄 Output file: {output_file}")
    print()
    
    # Load JSON data
    print("Loading JSON data...")
    json_data = load_json_file(input_file)
    if not json_data:
        sys.exit(1)
    
    # Extract tabular data
    print("Converting to tabular format...")
    rows = extract_tabular_data(json_data)
    
    if not rows:
        print("❌ Could not extract tabular data from JSON")
        sys.exit(1)
    
    # Write to CSV
    print("Writing to CSV...")
    success = write_to_csv(rows, output_file)
    
    if success:
        print("\n" + "=" * 60)
        print("✅ Conversion completed successfully!")
        print(f"📊 Output: {output_file}")
        print("=" * 60)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
