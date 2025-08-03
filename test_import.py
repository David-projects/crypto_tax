#!/usr/bin/env python3
"""
Test script to verify CSV import functionality
"""

import pandas as pd
from datetime import datetime
from dateutil import parser
import glob

def test_bitrue_import():
    """Test Bitrue CSV import"""
    print("Testing Bitrue CSV import...")
    
    bitrue_files = glob.glob('imports/bitrue/*.csv')
    print(f"Found {len(bitrue_files)} Bitrue files")
    
    for file_path in bitrue_files:
        try:
            df = pd.read_csv(file_path)
            print(f"✓ Successfully read {file_path}")
            print(f"  - Rows: {len(df)}")
            print(f"  - Columns: {list(df.columns)}")
            
            # Test date parsing
            if 'Date(UTC)' in df.columns:
                sample_date = df['Date(UTC)'].iloc[0]
                parsed_date = parser.parse(sample_date)
                print(f"  - Sample date: {sample_date} -> {parsed_date}")
            
        except Exception as e:
            print(f"✗ Error reading {file_path}: {e}")

def test_cryptocom_import():
    """Test Crypto.com CSV import"""
    print("\nTesting Crypto.com CSV import...")
    
    cryptocom_files = glob.glob('imports/crypto.com/*.csv')
    print(f"Found {len(cryptocom_files)} Crypto.com files")
    
    for file_path in cryptocom_files:
        try:
            df = pd.read_csv(file_path)
            print(f"✓ Successfully read {file_path}")
            print(f"  - Rows: {len(df)}")
            print(f"  - Columns: {list(df.columns)}")
            
            # Test timestamp parsing
            if 'Timestamp (UTC)' in df.columns:
                sample_timestamp = df['Timestamp (UTC)'].iloc[0]
                parsed_timestamp = parser.parse(sample_timestamp)
                print(f"  - Sample timestamp: {sample_timestamp} -> {parsed_timestamp}")
            
        except Exception as e:
            print(f"✗ Error reading {file_path}: {e}")

def get_uk_tax_year(transaction_date):
    """Get UK tax year for a given date (runs from April 6 to April 5)"""
    year = transaction_date.year
    if transaction_date.month < 4 or (transaction_date.month == 4 and transaction_date.day < 6):
        return year - 1
    return year

def test_tax_year_calculation():
    """Test UK tax year calculation"""
    print("\nTesting UK tax year calculation...")
    
    test_dates = [
        datetime(2024, 4, 5),   # Should be 2023/24
        datetime(2024, 4, 6),   # Should be 2024/25
        datetime(2024, 12, 31), # Should be 2024/25
        datetime(2025, 4, 5),   # Should be 2024/25
        datetime(2025, 4, 6),   # Should be 2025/26
    ]
    
    for test_date in test_dates:
        tax_year = get_uk_tax_year(test_date)
        print(f"  {test_date.strftime('%Y-%m-%d')} -> Tax year {tax_year}/{tax_year + 1}")

if __name__ == "__main__":
    print("=== Crypto Tax Calculator - Import Test ===\n")
    
    test_bitrue_import()
    test_cryptocom_import()
    test_tax_year_calculation()
    
    print("\n=== Test Complete ===") 