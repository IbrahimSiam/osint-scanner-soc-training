#!/usr/bin/env python3
"""Process SpiderFoot raw output into clean JSON format."""

import json
import sys
import os

def process_spiderfoot_output(target, scan_type, temp_file, output_file):
    """Parse SpiderFoot streaming JSON and write normalized output."""
    results = []

    try:
        if not os.path.exists(temp_file):
            print(f"[!] Temp file not found: {temp_file}")
            # Write empty result
            output = {
                "target": target,
                "scan_type": scan_type,
                "tool": "SpiderFoot",
                "results": [],
                "categorized": {},
                "summary": {
                    "total_results": 0,
                    "categories": 0,
                    "modules_run": 0,
                    "data_types": []
                }
            }
            os.makedirs(os.path.dirname(output_file), exist_ok=True)
            with open(output_file, 'w') as f:
                json.dump(output, f, indent=2)
            return

        with open(temp_file, 'r', errors='ignore') as f:
            content = f.read()

        # Try to parse as JSON array
        try:
            # Clean up the content - remove non-JSON lines
            lines = content.strip().split('\n')
            json_lines = []
            in_json = False

            for line in lines:
                stripped = line.strip()
                if stripped.startswith('[') or stripped.startswith('{'):
                    in_json = True
                if in_json:
                    json_lines.append(line)

            json_content = '\n'.join(json_lines)

            # Fix incomplete JSON array
            if json_content.startswith('[') and not json_content.rstrip().endswith(']'):
                json_content = json_content.rstrip().rstrip(',') + '\n]'

            data = json.loads(json_content)
            results = data if isinstance(data, list) else [data]

        except json.JSONDecodeError as e:
            print(f"[!] JSON decode error: {e}, trying line-by-line parsing")
            # Try parsing line by line (NDJSON format)
            for line in content.split('\n'):
                line = line.strip().rstrip(',')
                if line and line not in ['[', ']', '']:
                    try:
                        obj = json.loads(line)
                        results.append(obj)
                    except:
                        pass

    except Exception as e:
        print(f"[!] Error processing output: {e}")

    # Categorize results
    categorized = {}
    for r in results:
        rtype = r.get('type', 'Unknown')
        if rtype not in categorized:
            categorized[rtype] = []
        categorized[rtype].append({
            'data': r.get('data', ''),
            'module': r.get('module', 'unknown'),
            'source': r.get('source', '')
        })

    # Build final output
    output = {
        "target": target,
        "scan_type": scan_type,
        "tool": "SpiderFoot",
        "results": results,
        "categorized": categorized,
        "summary": {
            "total_results": len(results),
            "categories": len(categorized),
            "modules_run": len(set(r.get('module', 'unknown') for r in results)),
            "data_types": list(categorized.keys())
        }
    }

    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_file), exist_ok=True)

    with open(output_file, 'w') as f:
        json.dump(output, f, indent=2)

    print(f"")
    print(f"==============================================")
    print(f"SCAN RESULTS SUMMARY")
    print(f"==============================================")
    print(f"Target:         {target}")
    print(f"Total findings: {len(results)}")
    print(f"Data types:     {len(categorized)}")
    for dtype, items in categorized.items():
        print(f"  - {dtype}: {len(items)}")
    print(f"==============================================")
    print(f"Output written to: {output_file}")


if __name__ == "__main__":
    if len(sys.argv) < 5:
        print("Usage: process_output.py <target> <scan_type> <temp_file> <output_file>")
        sys.exit(1)

    target = sys.argv[1]
    scan_type = sys.argv[2]
    temp_file = sys.argv[3]
    output_file = sys.argv[4]

    process_spiderfoot_output(target, scan_type, temp_file, output_file)
