#!/bin/bash
set -e

# Sherlock entrypoint script
# Arguments: $1 = username, $2 = output_file, $3 = timeout (optional)

USERNAME=$1
OUTPUT_FILE=$2
TIMEOUT=${3:-60}

if [ -z "$USERNAME" ] || [ -z "$OUTPUT_FILE" ]; then
    echo '{"error": "Missing required arguments: username and output_file"}' > "${OUTPUT_FILE:-/output/error.json}"
    exit 1
fi

echo "Starting Sherlock scan for username: $USERNAME"
echo "Timeout: ${TIMEOUT}s"

# Capture stdout with site info (contains [+] SiteName: URL format)
TEMP_LOG="/output/sherlock_stdout.log"

# Run Sherlock and capture stdout (which has the site info)
# Note: Sherlock doesn't have native JSON output, so we parse stdout
sherlock \
    "$USERNAME" \
    --timeout "$TIMEOUT" \
    --print-found \
    --no-color \
    2>&1 | tee "$TEMP_LOG" || true

# Parse stdout log into JSON
python3 << EOF
import json
import re
import os

username = "$USERNAME"
temp_log = "$TEMP_LOG"
output_file = "$OUTPUT_FILE"

sites = {}
profiles_found = 0

try:
    if os.path.exists(temp_log):
        with open(temp_log, 'r') as f:
            for line in f:
                line = line.strip()
                # Parse lines like "[+] SiteName: https://url"
                # The site name may contain spaces but not colons before the URL
                match = re.match(r'\[\+\]\s+(.+?):\s+(https?://\S+)', line)
                if match:
                    site_name = match.group(1).strip()
                    url = match.group(2).strip()
                    sites[site_name] = {
                        "url": url,
                        "status": "Found"
                    }
                    profiles_found += 1

    output = {
        "username": username,
        "total_sites_checked": profiles_found,
        "profiles_found": profiles_found,
        "sites": sites
    }

    with open(output_file, 'w') as f:
        json.dump(output, f, indent=2)

    print(f"Parsed {profiles_found} profiles")

except Exception as e:
    print(f"Error parsing: {e}")
    output = {
        "username": username,
        "error": str(e),
        "total_sites_checked": 0,
        "profiles_found": 0,
        "sites": {}
    }
    with open(output_file, 'w') as f:
        json.dump(output, f, indent=2)
EOF

rm -f "$TEMP_LOG" 2>/dev/null || true
echo "Scan completed"
