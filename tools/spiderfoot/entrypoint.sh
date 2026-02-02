#!/bin/bash
# SpiderFoot entrypoint script - FIXED for stability
# Arguments: $1 = target, $2 = output_file, $3 = scan_type (optional)

TARGET=$1
OUTPUT_FILE=$2
SCAN_TYPE=${3:-"passive"}

if [ -z "$TARGET" ] || [ -z "$OUTPUT_FILE" ]; then
    echo '{"error": "Missing arguments", "results": [], "summary": {"total_results": 0}}' > "${OUTPUT_FILE:-/output/error.json}"
    exit 1
fi

# Create output directory if it doesn't exist
OUTPUT_DIR=$(dirname "$OUTPUT_FILE")
mkdir -p "$OUTPUT_DIR"

echo "=============================================="
echo "SpiderFoot - Comprehensive OSINT Scanner"
echo "=============================================="
echo "Target: $TARGET"
echo "Scan type: $SCAN_TYPE"
echo "Output file: $OUTPUT_FILE"
echo "Modules: 200+ available (150+ work without API keys)"
echo ""

# Create SpiderFoot config with API keys from environment
mkdir -p ~/.spiderfoot
cat > ~/.spiderfoot/SpiderFoot.cfg << SFCONFIG
[sfp_hunter]
api_key = ${SF_HUNTER_API_KEY:-}

[sfp_shodan]
api_key = ${SF_SHODAN_API_KEY:-}

[sfp_virustotal]
api_key = ${SF_VIRUSTOTAL_API_KEY:-}

[sfp_github]
api_key = ${SF_GITHUB_TOKEN:-}

[sfp_googlesearch]
api_key = ${SF_GOOGLE_API_KEY:-}
cse_id = ${SF_GOOGLE_CSE_ID:-}
SFCONFIG

# Log which API keys are available
echo "[*] API Keys configured:"
[ -n "$SF_HUNTER_API_KEY" ] && echo "  - Hunter.io: YES" || echo "  - Hunter.io: no"
[ -n "$SF_SHODAN_API_KEY" ] && echo "  - Shodan: YES" || echo "  - Shodan: no"
[ -n "$SF_VIRUSTOTAL_API_KEY" ] && echo "  - VirusTotal: YES" || echo "  - VirusTotal: no"
[ -n "$SF_GITHUB_TOKEN" ] && echo "  - GitHub: YES" || echo "  - GitHub: no"
echo ""

# Temp file for raw output
TEMP_OUTPUT="/tmp/sf_raw_$$.json"

echo "[*] Starting SpiderFoot scan..."
echo "=============================================="

# Run SpiderFoot CLI scan
# -s = target
# -u = use case (passive, footprint, investigate, all)
# -o json = JSON output format
# -q = quiet mode
python sf.py \
    -s "$TARGET" \
    -u "$SCAN_TYPE" \
    -o json \
    -q \
    2>&1 | tee "$TEMP_OUTPUT"

SF_EXIT=$?
echo ""
echo "[*] SpiderFoot exited with code: $SF_EXIT"
echo "[*] Raw output size: $(wc -c < "$TEMP_OUTPUT") bytes"

# Process output using Python script
echo "[*] Processing output..."
python3 /process_output.py "$TARGET" "$SCAN_TYPE" "$TEMP_OUTPUT" "$OUTPUT_FILE"

PROCESS_EXIT=$?
echo "[*] Process script exited with code: $PROCESS_EXIT"

# Verify output was created
if [ -f "$OUTPUT_FILE" ]; then
    echo "[*] Output file created successfully: $OUTPUT_FILE"
    echo "[*] Output file size: $(wc -c < "$OUTPUT_FILE") bytes"
else
    echo "[!] ERROR: Output file was not created!"
    # Create fallback output
    echo '{"error": "Failed to process output", "results": [], "summary": {"total_results": 0}}' > "$OUTPUT_FILE"
fi

# Cleanup
rm -f "$TEMP_OUTPUT" 2>/dev/null

echo ""
echo "Scan completed."
