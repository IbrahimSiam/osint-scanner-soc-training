#!/bin/bash
set -e

# OSRFramework entrypoint script
# Multi-target OSINT tool supporting: username, email, domain
# Arguments: $1 = target, $2 = output_file, $3 = target_type (username|email|domain)

TARGET=$1
OUTPUT_FILE=$2
TARGET_TYPE=${3:-"username"}

if [ -z "$TARGET" ] || [ -z "$OUTPUT_FILE" ]; then
    echo '{"error": "Missing required arguments: target and output_file"}' > "${OUTPUT_FILE:-/output/error.json}"
    exit 1
fi

echo "=============================================="
echo "OSRFramework - Open Source Research Framework"
echo "=============================================="
echo "Target: $TARGET"
echo "Target Type: $TARGET_TYPE"
echo "Output: $OUTPUT_FILE"
echo ""

# Create temp output directory for OSRFramework
TEMP_DIR="/output/osrf_temp_$$"
mkdir -p "$TEMP_DIR"

# Run appropriate tool based on target type
case "$TARGET_TYPE" in
    "username")
        echo "[*] Running usufy - Username search across 300+ platforms"
        echo ""
        # usufy searches for usernames across social networks
        # -n: nickname(s) to search
        # -e: extension (json)
        # -o: output folder
        # -T: threads (reduce for stability)
        osrf usufy -n "$TARGET" -e json -o "$TEMP_DIR" -T 16 2>&1 || true
        RESULT_FILE=$(find "$TEMP_DIR" -name "*.json" -type f | head -1)
        ;;

    "email")
        echo "[*] Running mailfy - Email verification across 22+ providers"
        echo ""
        # mailfy checks if email exists on various services
        # Can take email (-m) or nickname (-n) to generate emails
        # Using -m for direct email check
        osrf mailfy -m "$TARGET" -e json -o "$TEMP_DIR" 2>&1 || true
        RESULT_FILE=$(find "$TEMP_DIR" -name "*.json" -type f | head -1)
        ;;

    "domain")
        echo "[*] Running domainfy - Domain research across 1500+ TLDs"
        echo ""
        # domainfy checks domain availability across TLDs
        # -n: base name to check
        # -t: TLD type (all, cc, generic, etc.)
        # Using 'generic' for common TLDs, can use 'all' for comprehensive
        osrf domainfy -n "$TARGET" -e json -o "$TEMP_DIR" -t generic 2>&1 || true
        RESULT_FILE=$(find "$TEMP_DIR" -name "*.json" -type f | head -1)
        ;;

    *)
        echo "Error: Unknown target_type '$TARGET_TYPE'. Supported: username, email, domain"
        echo '{"error": "Unknown target_type. Supported: username, email, domain"}' > "$OUTPUT_FILE"
        rm -rf "$TEMP_DIR"
        exit 1
        ;;
esac

echo ""
echo "=============================================="
echo "Processing Results"
echo "=============================================="

# Parse OSRFramework output and create unified JSON
python3 << EOF
import json
import os
import glob
from datetime import datetime

target = "$TARGET"
target_type = "$TARGET_TYPE"
output_file = "$OUTPUT_FILE"
temp_dir = "$TEMP_DIR"
result_file = "$RESULT_FILE" if "$RESULT_FILE" else None

def parse_usufy_output(data):
    """Parse usufy (username search) output"""
    profiles = []

    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                profiles.append({
                    "platform": item.get("value", {}).get("platform", item.get("platform", "Unknown")),
                    "url": item.get("value", {}).get("profileURL", item.get("profileURL", "")),
                    "username": item.get("value", {}).get("i3visioAlias", target),
                    "status": "found"
                })
    elif isinstance(data, dict):
        # Handle different OSRFramework output formats
        for key, value in data.items():
            if isinstance(value, dict) and "profileURL" in value:
                profiles.append({
                    "platform": value.get("platform", key),
                    "url": value.get("profileURL", ""),
                    "username": value.get("i3visioAlias", target),
                    "status": "found"
                })

    return profiles

def parse_mailfy_output(data):
    """Parse mailfy (email verification) output"""
    results = []

    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                results.append({
                    "platform": item.get("value", {}).get("platform", item.get("platform", "Unknown")),
                    "email": item.get("value", {}).get("i3visioAlias", target),
                    "status": "registered" if item.get("value", {}).get("registered", True) else "not_found"
                })
    elif isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, dict):
                results.append({
                    "platform": value.get("platform", key),
                    "email": value.get("i3visioAlias", target),
                    "status": "registered" if value.get("registered", True) else "not_found"
                })

    return results

def parse_domainfy_output(data):
    """Parse domainfy (domain research) output"""
    domains = []

    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                domains.append({
                    "domain": item.get("value", {}).get("domain", item.get("domain", "")),
                    "tld": item.get("value", {}).get("tld", ""),
                    "status": "registered" if item.get("value", {}).get("exists", True) else "available"
                })
    elif isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, dict):
                domains.append({
                    "domain": value.get("domain", key),
                    "tld": value.get("tld", ""),
                    "status": "registered" if value.get("exists", True) else "available"
                })

    return domains

# Initialize output structure
output = {
    "target": target,
    "target_type": target_type,
    "tool": "OSRFramework",
    "scan_time": datetime.now().isoformat(),
    "results": [],
    "summary": {
        "total_found": 0
    }
}

try:
    # Find all JSON files in temp directory
    json_files = glob.glob(os.path.join(temp_dir, "**/*.json"), recursive=True)

    raw_data = []
    for jf in json_files:
        try:
            with open(jf, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read().strip()
                if content:
                    data = json.loads(content)
                    if isinstance(data, list):
                        raw_data.extend(data)
                    else:
                        raw_data.append(data)
        except json.JSONDecodeError as e:
            print(f"Warning: Could not parse {jf}: {e}")
        except Exception as e:
            print(f"Warning: Error reading {jf}: {e}")

    # Parse based on target type
    if target_type == "username":
        output["profiles"] = parse_usufy_output(raw_data)
        output["summary"]["profiles_found"] = len(output["profiles"])
        output["summary"]["total_found"] = len(output["profiles"])
        output["results"] = output["profiles"]

    elif target_type == "email":
        output["email_results"] = parse_mailfy_output(raw_data)
        registered = [r for r in output["email_results"] if r.get("status") == "registered"]
        output["summary"]["services_checked"] = len(output["email_results"])
        output["summary"]["services_registered"] = len(registered)
        output["summary"]["total_found"] = len(registered)
        output["results"] = output["email_results"]

    elif target_type == "domain":
        output["domains"] = parse_domainfy_output(raw_data)
        registered = [d for d in output["domains"] if d.get("status") == "registered"]
        output["summary"]["tlds_checked"] = len(output["domains"])
        output["summary"]["domains_registered"] = len(registered)
        output["summary"]["total_found"] = len(registered)
        output["results"] = output["domains"]

    # Include raw data for debugging if needed
    if not output["results"] and raw_data:
        output["raw_data"] = raw_data[:10]  # First 10 items for debugging
        output["warning"] = "Could not parse standard format, raw data included"

except Exception as e:
    output["error"] = str(e)
    output["warning"] = "Error during parsing"
    print(f"Error: {e}")

# Write output
with open(output_file, 'w') as f:
    json.dump(output, f, indent=2)

# Print summary
print("")
print(f"Target: {target}")
print(f"Type: {target_type}")
print(f"Results found: {output['summary'].get('total_found', 0)}")
EOF

# Cleanup temp directory
rm -rf "$TEMP_DIR"

echo ""
echo "=============================================="
echo "Scan completed"
echo "=============================================="
