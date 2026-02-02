#!/bin/bash
set -e

# Holehe entrypoint script
# Arguments: $1 = email, $2 = output_file

EMAIL=$1
OUTPUT_FILE=$2

if [ -z "$EMAIL" ] || [ -z "$OUTPUT_FILE" ]; then
    echo '{"error": "Missing required arguments: email and output_file"}' > "${OUTPUT_FILE:-/output/error.json}"
    exit 1
fi

echo "Starting Holehe scan for email: $EMAIL"

# Run holehe and capture output
# --no-clear: don't clear terminal (keeps output parseable)
# --no-color: no ANSI codes
# -T 30: 30s timeout per site
TEMP_OUTPUT="/output/holehe_temp.txt"
holehe "$EMAIL" --no-color --no-clear -T 30 2>&1 | grep -E '^\[[\+x\-]\]' > "$TEMP_OUTPUT" || true

# Debug: show what was captured
echo "Captured lines:"
cat "$TEMP_OUTPUT"
echo ""

# Parse output to JSON
python3 << EOF
import re
import json

email = "$EMAIL"
temp_output = "$TEMP_OUTPUT"
output_file = "$OUTPUT_FILE"

results = []

try:
    with open(temp_output, 'r') as f:
        for line in f:
            line = line.strip()
            # Skip legend/header lines
            if 'Email used' in line or 'Rate limit' in line or not line:
                continue
            # Parse lines like "[+] amazon.com" (registered) or "[x] adobe.com" (not registered)
            if line.startswith('[+]') or line.startswith('[x]') or line.startswith('[-]'):
                match = re.match(r'\[([\+x\-])\]\s+([a-zA-Z0-9\.\-]+\.[a-zA-Z]{2,})', line)
                if match:
                    status = match.group(1)
                    site = match.group(2).strip()
                    results.append({
                        'site': site,
                        'exists': status == '+',
                        'status': 'registered' if status == '+' else ('not_registered' if status == 'x' else 'error')
                    })
except Exception as e:
    print(f"Warning: {e}")

output = {
    'email': email,
    'sites_checked': len(results),
    'sites_found': len([r for r in results if r['exists']]),
    'results': results
}

with open(output_file, 'w') as f:
    json.dump(output, f, indent=2)

print(f"Found {output['sites_found']} sites where email is registered")
EOF

# Cleanup
rm -f "$TEMP_OUTPUT" 2>/dev/null || true

echo "Scan completed"
