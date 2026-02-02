#!/bin/bash
# Amass entrypoint script - Advanced Subdomain Enumeration
# Arguments: $1 = target (domain), $2 = output_file, $3 = mode (optional: passive|active)

TARGET=$1
OUTPUT_FILE=$2
MODE=${3:-"active"}  # active (default for max data) or passive

if [ -z "$TARGET" ] || [ -z "$OUTPUT_FILE" ]; then
    echo '{"error": "Missing required arguments: target and output_file"}' > "${OUTPUT_FILE:-/output/error.json}"
    exit 1
fi

# Validate mode
if [ "$MODE" != "passive" ] && [ "$MODE" != "active" ]; then
    echo "[!] Invalid mode '$MODE', defaulting to 'passive'"
    MODE="passive"
fi

echo "=============================================="
echo "Amass - OWASP Subdomain Enumeration"
echo "=============================================="
echo "Target: $TARGET"
echo "Mode: $MODE"
echo ""

# Create temporary files for output
AMASS_OUTPUT="/output/amass_temp_$$.txt"
AMASS_DIR="/output/amass_data_$$"
mkdir -p "$AMASS_DIR"

# Build amass command based on mode
AMASS_CMD="amass enum"

if [ "$MODE" = "passive" ]; then
    echo "[*] Running PASSIVE enumeration (safer, no direct contact with target)"
    echo "[*] This mode only uses data sources and does not validate findings"
    AMASS_CMD="$AMASS_CMD -passive"
else
    echo "[*] Running ACTIVE enumeration (MAXIMUM DATA - contacts target directly)"
    echo "[*] This mode includes DNS validation, zone transfers, certificate retrieval, and brute force"
    AMASS_CMD="$AMASS_CMD -active -brute -alts"
fi

# Add common options for MAXIMUM DATA
# -d: target domain
# -o: text output file
# -dir: directory for graph database
# -timeout: timeout in minutes
# -v: verbose output for progress tracking
# -rf: resolvers file (use public DNS for reliability)
# -max-dns-queries: increase query limit
AMASS_CMD="$AMASS_CMD -d $TARGET -o $AMASS_OUTPUT -dir $AMASS_DIR -timeout 12 -v"

echo ""
echo "[*] Command: $AMASS_CMD"
echo "=============================================="
echo ""

# Run Amass
$AMASS_CMD 2>&1

AMASS_EXIT_CODE=$?
echo ""
echo "[*] Amass completed with exit code: $AMASS_EXIT_CODE"

# Parse output and create JSON
if [ -f "$AMASS_OUTPUT" ]; then
    echo "[*] Processing results..."

    # Count subdomains
    SUBDOMAIN_COUNT=$(wc -l < "$AMASS_OUTPUT" 2>/dev/null || echo "0")
    SUBDOMAIN_COUNT=$(echo "$SUBDOMAIN_COUNT" | tr -d ' ')

    # Read subdomains into JSON array
    SUBDOMAINS_JSON="["
    FIRST=true
    while IFS= read -r line || [ -n "$line" ]; do
        subdomain=$(echo "$line" | tr -d '\r\n' | xargs)
        if [ -n "$subdomain" ]; then
            if [ "$FIRST" = true ]; then
                FIRST=false
            else
                SUBDOMAINS_JSON="$SUBDOMAINS_JSON,"
            fi
            SUBDOMAINS_JSON="$SUBDOMAINS_JSON\"$subdomain\""
        fi
    done < "$AMASS_OUTPUT"
    SUBDOMAINS_JSON="$SUBDOMAINS_JSON]"

    # Get unique root domains and IP addresses by querying the graph database
    # First, try to get IPs using amass db command if available
    IP_ADDRESSES_JSON="[]"
    SOURCES_JSON="[]"

    # Try to get IP addresses from the database
    IP_TEMP="/output/amass_ips_$$.txt"
    amass db -dir "$AMASS_DIR" -d "$TARGET" -show -ip 2>/dev/null | grep -oE '\b([0-9]{1,3}\.){3}[0-9]{1,3}\b' | sort -u > "$IP_TEMP" 2>/dev/null || true

    if [ -f "$IP_TEMP" ] && [ -s "$IP_TEMP" ]; then
        IP_ADDRESSES_JSON="["
        FIRST_IP=true
        while IFS= read -r ip || [ -n "$ip" ]; do
            ip=$(echo "$ip" | tr -d '\r\n' | xargs)
            if [ -n "$ip" ]; then
                if [ "$FIRST_IP" = true ]; then
                    FIRST_IP=false
                else
                    IP_ADDRESSES_JSON="$IP_ADDRESSES_JSON,"
                fi
                IP_ADDRESSES_JSON="$IP_ADDRESSES_JSON\"$ip\""
            fi
        done < "$IP_TEMP"
        IP_ADDRESSES_JSON="$IP_ADDRESSES_JSON]"
        rm -f "$IP_TEMP"
    fi

    # Calculate IP count
    IP_COUNT=$(echo "$IP_ADDRESSES_JSON" | jq 'length' 2>/dev/null || echo "0")

    # Get current timestamp
    SCAN_TIME=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

    # Create final JSON output
    cat > "$OUTPUT_FILE" << EOF
{
  "target": "$TARGET",
  "scan_time": "$SCAN_TIME",
  "tool": "amass",
  "tool_version": "4.x",
  "mode": "$MODE",
  "subdomains_found": $SUBDOMAINS_JSON,
  "ip_addresses": $IP_ADDRESSES_JSON,
  "summary": {
    "total_subdomains": $SUBDOMAIN_COUNT,
    "total_ip_addresses": $IP_COUNT,
    "scan_mode": "$MODE",
    "exit_code": $AMASS_EXIT_CODE
  }
}
EOF

    echo ""
    echo "=============================================="
    echo "SCAN RESULTS SUMMARY"
    echo "=============================================="
    echo "Target:           $TARGET"
    echo "Mode:             $MODE"
    echo "Subdomains found: $SUBDOMAIN_COUNT"
    echo "IP addresses:     $IP_COUNT"
    echo "=============================================="

else
    echo "[!] No output file generated"

    # Create empty results JSON
    SCAN_TIME=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    cat > "$OUTPUT_FILE" << EOF
{
  "target": "$TARGET",
  "scan_time": "$SCAN_TIME",
  "tool": "amass",
  "tool_version": "4.x",
  "mode": "$MODE",
  "subdomains_found": [],
  "ip_addresses": [],
  "summary": {
    "total_subdomains": 0,
    "total_ip_addresses": 0,
    "scan_mode": "$MODE",
    "exit_code": $AMASS_EXIT_CODE,
    "note": "No results found or scan timed out"
  }
}
EOF

    echo ""
    echo "=============================================="
    echo "SCAN RESULTS SUMMARY"
    echo "=============================================="
    echo "Target:           $TARGET"
    echo "Mode:             $MODE"
    echo "Subdomains found: 0"
    echo "IP addresses:     0"
    echo "Note:             No results found"
    echo "=============================================="
fi

# Cleanup temporary files
rm -f "$AMASS_OUTPUT" 2>/dev/null
rm -rf "$AMASS_DIR" 2>/dev/null

echo ""
echo "Scan completed"
echo "Output saved to: $OUTPUT_FILE"
exit 0
