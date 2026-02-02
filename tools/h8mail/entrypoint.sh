#!/bin/bash
# h8mail entrypoint script - Email OSINT & Breach Hunting
# Arguments: $1 = target (email), $2 = output_file

EMAIL=$1
OUTPUT_FILE=$2

if [ -z "$EMAIL" ] || [ -z "$OUTPUT_FILE" ]; then
    echo '{"error": "Missing required arguments: email and output_file"}' > "${OUTPUT_FILE:-/output/error.json}"
    exit 1
fi

echo "=============================================="
echo "h8mail - Email Breach Hunter"
echo "=============================================="
echo "Target Email: $EMAIL"
echo ""

# Create temp output directory
TEMP_DIR="/tmp/h8mail_$$"
mkdir -p "$TEMP_DIR"

# Check for API keys config
CONFIG_FILE="/config/h8mail_config.ini"
API_ARGS=""

if [ -f "$CONFIG_FILE" ]; then
    echo "[*] Found h8mail config at $CONFIG_FILE"
    API_ARGS="-c $CONFIG_FILE"
else
    echo "[*] No API config found, using free sources only"
    # Check for individual API keys from environment
    if [ -n "$HIBP_API_KEY" ]; then
        API_ARGS="$API_ARGS -k hibp:$HIBP_API_KEY"
    fi
    if [ -n "$HUNTER_API_KEY" ]; then
        API_ARGS="$API_ARGS -k hunter:$HUNTER_API_KEY"
    fi
    if [ -n "$SNUSBASE_API_KEY" ]; then
        API_ARGS="$API_ARGS -k snusbase:$SNUSBASE_API_KEY"
    fi
    if [ -n "$LEAKCHECK_API_KEY" ]; then
        API_ARGS="$API_ARGS -k leakcheck:$LEAKCHECK_API_KEY"
    fi
fi

echo "[*] Starting h8mail breach search..."
echo "=============================================="

# Run h8mail with JSON output
# -t: target email
# -j: JSON output file
# --chase: chase related emails found
h8mail -t "$EMAIL" \
    -j "$TEMP_DIR/h8mail_output.json" \
    --chase limit=3 \
    $API_ARGS \
    2>&1 | tee "$TEMP_DIR/h8mail_log.txt"

echo ""
echo "[*] Parsing h8mail results..."

# Parse h8mail output into our unified format
python3 << EOF
import json
import os
import re
from datetime import datetime

email = "$EMAIL"
output_file = "$OUTPUT_FILE"
temp_dir = "$TEMP_DIR"

result = {
    "target": email,
    "scan_time": datetime.now().isoformat(),
    "tool": "h8mail",
    "tool_version": "2.5",
    "breaches": [],
    "leaked_passwords": [],
    "related_emails": [],
    "sources_checked": [],
    "raw_data": [],
    "summary": {}
}

# Parse h8mail JSON output
json_output = os.path.join(temp_dir, "h8mail_output.json")
log_output = os.path.join(temp_dir, "h8mail_log.txt")

try:
    if os.path.exists(json_output):
        with open(json_output, 'r') as f:
            h8mail_data = json.load(f)

        # h8mail JSON format: {"targets": [{"target": "email", "data": [...]}]}
        if "targets" in h8mail_data:
            for target_data in h8mail_data["targets"]:
                if target_data.get("target", "").lower() == email.lower():
                    for item in target_data.get("data", []):
                        # Each item can be a breach or leak entry
                        entry = {
                            "source": item.get("source", "unknown"),
                            "data": item.get("data", item.get("password", "")),
                            "breach_name": item.get("breach", item.get("name", "")),
                        }

                        # Determine if it's a password or just breach info
                        data_str = str(entry["data"]).lower()
                        if any(x in data_str for x in ["pass", "pwd", "hash", ":"]):
                            result["leaked_passwords"].append(entry)
                        else:
                            result["breaches"].append(entry)

                        result["raw_data"].append(item)

        # Extract related emails if chased
        for target_data in h8mail_data.get("targets", []):
            target_email = target_data.get("target", "")
            if target_email.lower() != email.lower():
                result["related_emails"].append(target_email)

except Exception as e:
    print(f"[!] Error parsing JSON: {e}")

# Also parse log output for additional info
try:
    if os.path.exists(log_output):
        with open(log_output, 'r') as f:
            log_content = f.read()

        # Extract sources checked
        source_patterns = [
            r'\[(\w+)\].*checking',
            r'Querying (\w+)',
            r'Searching (\w+)',
        ]
        for pattern in source_patterns:
            matches = re.findall(pattern, log_content, re.IGNORECASE)
            result["sources_checked"].extend(matches)
        result["sources_checked"] = list(set(result["sources_checked"]))

        # Look for breach mentions in log
        breach_patterns = [
            r'Found in[:\s]+(\S+)',
            r'Breach[:\s]+(\S+)',
            r'\[!\].*?([A-Za-z0-9_]+)\s+breach',
        ]
        for pattern in breach_patterns:
            matches = re.findall(pattern, log_content, re.IGNORECASE)
            for match in matches:
                if match not in [b.get("breach_name") for b in result["breaches"]]:
                    result["breaches"].append({
                        "source": "h8mail",
                        "breach_name": match,
                        "data": ""
                    })

        # Look for password patterns
        pwd_patterns = [
            r'Password[:\s]+(\S+)',
            r':([A-Za-z0-9!@#$%^&*]{6,})',  # Common password format after colon
        ]
        for pattern in pwd_patterns:
            matches = re.findall(pattern, log_content)
            for match in matches:
                if len(match) >= 6 and match not in [p.get("data") for p in result["leaked_passwords"]]:
                    result["leaked_passwords"].append({
                        "source": "h8mail_log",
                        "data": match,
                        "breach_name": "unknown"
                    })

except Exception as e:
    print(f"[!] Error parsing log: {e}")

# Deduplicate
seen_breaches = set()
unique_breaches = []
for b in result["breaches"]:
    key = f"{b.get('breach_name', '')}:{b.get('source', '')}"
    if key not in seen_breaches:
        seen_breaches.add(key)
        unique_breaches.append(b)
result["breaches"] = unique_breaches

# Build summary
result["summary"] = {
    "total_breaches": len(result["breaches"]),
    "leaked_passwords_found": len(result["leaked_passwords"]),
    "related_emails_found": len(result["related_emails"]),
    "sources_checked": len(result["sources_checked"]),
    "total_findings": len(result["breaches"]) + len(result["leaked_passwords"]) + len(result["related_emails"]),
}

# Write output
with open(output_file, 'w') as f:
    json.dump(result, f, indent=2)

print("")
print("==============================================")
print("H8MAIL BREACH SCAN RESULTS")
print("==============================================")
print(f"Email Checked:        {email}")
print(f"Sources Checked:      {len(result['sources_checked'])}")
print(f"Breaches Found:       {len(result['breaches'])}")
print(f"Leaked Passwords:     {len(result['leaked_passwords'])}")
print(f"Related Emails:       {len(result['related_emails'])}")
print("----------------------------------------------")
print(f"TOTAL FINDINGS:       {result['summary']['total_findings']}")
print("==============================================")

if result["breaches"]:
    print("")
    print("BREACHES DETECTED:")
    for b in result["breaches"][:10]:  # Show first 10
        print(f"  - {b.get('breach_name', 'Unknown')} ({b.get('source', 'unknown')})")

if result["leaked_passwords"]:
    print("")
    print("WARNING: Leaked passwords found!")
    print("  (Details in output file for security)")

EOF

# Cleanup
rm -rf "$TEMP_DIR" 2>/dev/null || true

echo ""
echo "Scan completed successfully"
echo "Output saved to: $OUTPUT_FILE"
exit 0
