#!/bin/bash
set -e

# Social Analyzer entrypoint script
# Arguments: $1 = username, $2 = output_file

USERNAME=$1
OUTPUT_FILE=$2

if [ -z "$USERNAME" ] || [ -z "$OUTPUT_FILE" ]; then
    echo '{"error": "Missing required arguments: username and output_file"}' > "${OUTPUT_FILE:-/output/error.json}"
    exit 1
fi

echo "Starting Social Analyzer scan for username: $USERNAME"

TEMP_OUTPUT="/output/social_temp.json"

# Run social-analyzer via app.py (the correct way for this repo)
# Using --mode fast and --top 100 to limit sites and speed up scan
# --profiles detected returns only found profiles
python3 /app/app.py --username "$USERNAME" --output json --mode fast --top 100 --profiles detected > "$TEMP_OUTPUT" 2>&1 || true

# Process output (always run python to create output file)
python3 << EOF
import json
import os

username = "$USERNAME"
temp_output = "$TEMP_OUTPUT"
output_file = "$OUTPUT_FILE"

profiles = []

try:
    if os.path.exists(temp_output) and os.path.getsize(temp_output) > 0:
        with open(temp_output, 'r') as f:
            data = json.load(f)

        # Normalize output from social-analyzer
        if isinstance(data, dict):
            # Social analyzer returns {"detected": [...]} format
            profiles = data.get('detected', [])
            if not profiles:
                profiles = data.get('results', data.get('profiles', []))
            # If still dict with no recognized keys, wrap as single result
            if not profiles and data and data != {}:
                profiles = [data]
        elif isinstance(data, list):
            profiles = data
except Exception as e:
    print(f"Warning: {e}")

output = {
    "username": username,
    "profiles_found": len(profiles),
    "profiles": profiles
}

with open(output_file, 'w') as f:
    json.dump(output, f, indent=2)

print(f"Found {len(profiles)} profiles")
EOF

rm -f "$TEMP_OUTPUT" 2>/dev/null || true
echo "Scan completed"
