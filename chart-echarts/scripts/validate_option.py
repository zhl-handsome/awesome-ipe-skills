#!/usr/bin/env python3
"""
ECharts Option Validator

Validates that a JSON string is a valid ECharts option configuration.
Usage: python validate_option.py <file.json>
"""

import json
import sys


def validate_echarts_option(json_string):
    """
    Validate ECharts option JSON structure.

    Args:
        json_string: JSON string to validate

    Returns:
        tuple: (is_valid, error_message)
    """
    try:
        option = json.loads(json_string)
    except json.JSONDecodeError as e:
        return False, f"Invalid JSON: {e}"

    # Basic structure checks
    if not isinstance(option, dict):
        return False, "Root must be an object"

    # Check for required/expected fields
    expected_fields = ['series']
    for field in expected_fields:
        if field not in option:
            return False, f"Missing required field: {field}"

    # Validate series
    if not isinstance(option.get('series'), list):
        return False, "series must be an array"

    for i, series in enumerate(option.get('series', [])):
        if 'type' not in series:
            return False, f"series[{i}] missing 'type' field"

        series_type = series['type']
        if series_type not in ['line', 'bar', 'pie', 'scatter', 'effectScatter']:
            return False, f"series[{i}] has invalid type: {series_type}"

    return True, "Valid ECharts option"


def main():
    if len(sys.argv) < 2:
        print("Usage: python validate_option.py <file.json>")
        sys.exit(1)

    file_path = sys.argv[1]

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except FileNotFoundError:
        print(f"Error: File not found: {file_path}")
        sys.exit(1)

    is_valid, message = validate_echarts_option(content)

    if is_valid:
        print(f"✅ {message}")
        sys.exit(0)
    else:
        print(f"❌ {message}")
        sys.exit(1)


if __name__ == "__main__":
    main()
