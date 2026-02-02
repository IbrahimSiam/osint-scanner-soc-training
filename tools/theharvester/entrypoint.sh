#!/bin/bash
# theHarvester entrypoint script - MAXIMIZED DATA COLLECTION
# Arguments: $1 = target (domain/company), $2 = output_file, $3 = mode (optional: quick|full)

TARGET=$1
OUTPUT_FILE=$2
MODE=${3:-"full"}  # quick or full

# Create theHarvester api-keys.yaml from environment variables
mkdir -p /root/.theHarvester
cat > /root/.theHarvester/api-keys.yaml << EOF
apikeys:
  bevigil:
    key: ${BEVIGIL_API_KEY:-}
  builtwith:
    key: ${BUILTWITH_API_KEY:-}
  censys:
    id: ${CENSYS_API_ID:-}
    secret: ${CENSYS_API_SECRET:-}
  criminalip:
    key: ${CRIMINALIP_API_KEY:-}
  fullhunt:
    key: ${FULLHUNT_API_KEY:-}
  github:
    key: ${GITHUB_TOKEN:-}
  hunter:
    key: ${HUNTER_API_KEY:-}
  hunterhow:
    key: ${HUNTERHOW_API_KEY:-}
  intelx:
    key: ${INTELX_API_KEY:-}
  netlas:
    key: ${NETLAS_API_KEY:-}
  onyphe:
    key: ${ONYPHE_API_KEY:-}
  pentesttools:
    key: ${PENTESTTOOLS_API_KEY:-}
  projectdiscovery:
    key: ${PROJECTDISCOVERY_API_KEY:-}
  rocketreach:
    key: ${ROCKETREACH_API_KEY:-}
  securitytrails:
    key: ${SECURITYTRAILS_API_KEY:-}
  shodan:
    key: ${SHODAN_API_KEY:-}
  tomba:
    key: ${TOMBA_API_KEY:-}
    secret: ${TOMBA_SECRET:-}
  virustotal:
    key: ${VIRUSTOTAL_API_KEY:-}
  whoisxml:
    key: ${WHOISXML_API_KEY:-}
  zoomeye:
    key: ${ZOOMEYE_API_KEY:-}
EOF

if [ -z "$TARGET" ] || [ -z "$OUTPUT_FILE" ]; then
    echo '{"error": "Missing required arguments: target and output_file"}' > "${OUTPUT_FILE:-/output/error.json}"
    exit 1
fi

echo "=============================================="
echo "theHarvester v4.10 - OSINT Domain Recon"
echo "=============================================="
echo "Target: $TARGET"
echo "Mode: $MODE"
echo ""

# ============================================
# FREE SOURCES (No API key required)
# ============================================
FREE_SOURCES="baidu,brave,crtsh,dnsdumpster,duckduckgo,hackertarget,otx,rapiddns,robtex,subdomaincenter,threatcrowd,urlscan,waybackarchive,yahoo"

# Additional free sources (may have rate limits)
FREE_SOURCES="${FREE_SOURCES},certspotter,commoncrawl"

# ============================================
# API SOURCES (Add when keys available)
# ============================================
API_SOURCES=""

if [ -n "$HUNTER_API_KEY" ]; then
    API_SOURCES="${API_SOURCES},hunter"
    echo "[+] Hunter.io enabled (email intelligence)"
fi

if [ -n "$SHODAN_API_KEY" ]; then
    API_SOURCES="${API_SOURCES},shodan"
    echo "[+] Shodan enabled (infrastructure intel)"
fi

if [ -n "$VIRUSTOTAL_API_KEY" ]; then
    API_SOURCES="${API_SOURCES},virustotal"
    echo "[+] VirusTotal enabled"
fi

if [ -n "$GITHUB_TOKEN" ]; then
    API_SOURCES="${API_SOURCES},github-code"
    echo "[+] GitHub Code Search enabled"
fi

if [ -n "$SECURITYTRAILS_API_KEY" ]; then
    API_SOURCES="${API_SOURCES},securityTrails"
    echo "[+] SecurityTrails enabled"
fi

if [ -n "$CENSYS_API_ID" ] && [ -n "$CENSYS_API_SECRET" ]; then
    API_SOURCES="${API_SOURCES},censys"
    echo "[+] Censys enabled"
fi

if [ -n "$FULLHUNT_API_KEY" ]; then
    API_SOURCES="${API_SOURCES},fullhunt"
    echo "[+] FullHunt enabled"
fi

if [ -n "$INTELX_API_KEY" ]; then
    API_SOURCES="${API_SOURCES},intelx"
    echo "[+] IntelX enabled"
fi

if [ -n "$PROJECTDISCOVERY_API_KEY" ]; then
    API_SOURCES="${API_SOURCES},projectdiscovery"
    echo "[+] ProjectDiscovery enabled"
fi

if [ -n "$NETLAS_API_KEY" ]; then
    API_SOURCES="${API_SOURCES},netlas"
    echo "[+] Netlas enabled"
fi

if [ -n "$WHOISXML_API_KEY" ]; then
    API_SOURCES="${API_SOURCES},whoisxml"
    echo "[+] WhoisXML enabled"
fi

# Combine sources
ALL_SOURCES="${FREE_SOURCES}${API_SOURCES}"

echo ""
echo "Data Sources: $(echo $ALL_SOURCES | tr ',' '\n' | wc -l) sources"
echo "Sources: $ALL_SOURCES"
echo ""

# Get base path WITHOUT .json extension
OUTPUT_DIR=$(dirname "$OUTPUT_FILE")
OUTPUT_BASE="${OUTPUT_DIR}/harvester_output"

# ============================================
# SCAN OPTIONS
# ============================================
SCAN_OPTIONS=""

# Increase result limit for comprehensive results
SCAN_OPTIONS="$SCAN_OPTIONS -l 1000"

# Enable DNS lookup for discovered hosts
SCAN_OPTIONS="$SCAN_OPTIONS -n"

if [ "$MODE" = "full" ]; then
    echo "[*] Full mode: DNS brute force + takeover check enabled"
    # DNS brute force (finds more subdomains)
    SCAN_OPTIONS="$SCAN_OPTIONS -c"
    # Check for subdomain takeovers
    SCAN_OPTIONS="$SCAN_OPTIONS -t"
fi

# Add Shodan lookup if key available (queries discovered hosts against Shodan)
if [ -n "$SHODAN_API_KEY" ]; then
    SCAN_OPTIONS="$SCAN_OPTIONS -s"
fi

echo "[*] Running theHarvester with options: $SCAN_OPTIONS"
echo "=============================================="
echo ""

# Run theHarvester
python theHarvester.py \
    -d "$TARGET" \
    -b "$ALL_SOURCES" \
    -f "$OUTPUT_BASE" \
    $SCAN_OPTIONS \
    2>&1

# theHarvester creates: harvester_output.json and harvester_output.xml
if [ -f "${OUTPUT_BASE}.json" ]; then
    # Enhance output with scan metadata
    python3 << EOF
import json
import os
from datetime import datetime

output_base = "${OUTPUT_BASE}"
output_file = "${OUTPUT_FILE}"
target = "${TARGET}"
mode = "${MODE}"
sources = "${ALL_SOURCES}"

try:
    with open(f"{output_base}.json", 'r') as f:
        data = json.load(f)

    # Add metadata
    data['scan_metadata'] = {
        'target': target,
        'mode': mode,
        'sources_used': sources.split(','),
        'sources_count': len(sources.split(',')),
        'scan_time': datetime.now().isoformat(),
        'tool_version': '4.10.0'
    }

    # Count findings
    emails = data.get('emails', [])
    hosts = data.get('hosts', [])
    ips = data.get('ips', [])
    asns = data.get('asns', [])
    interesting_urls = data.get('interesting_urls', [])

    data['summary'] = {
        'emails_found': len(emails) if isinstance(emails, list) else 0,
        'hosts_found': len(hosts) if isinstance(hosts, list) else 0,
        'ips_found': len(ips) if isinstance(ips, list) else 0,
        'asns_found': len(asns) if isinstance(asns, list) else 0,
        'urls_found': len(interesting_urls) if isinstance(interesting_urls, list) else 0,
        'total_findings': (
            (len(emails) if isinstance(emails, list) else 0) +
            (len(hosts) if isinstance(hosts, list) else 0) +
            (len(ips) if isinstance(ips, list) else 0)
        )
    }

    with open(output_file, 'w') as f:
        json.dump(data, f, indent=2)

    print(f"")
    print(f"==============================================")
    print(f"SCAN RESULTS SUMMARY")
    print(f"==============================================")
    print(f"Emails found:  {data['summary']['emails_found']}")
    print(f"Hosts found:   {data['summary']['hosts_found']}")
    print(f"IPs found:     {data['summary']['ips_found']}")
    print(f"ASNs found:    {data['summary']['asns_found']}")
    print(f"URLs found:    {data['summary']['urls_found']}")
    print(f"----------------------------------------------")
    print(f"TOTAL:         {data['summary']['total_findings']} findings")
    print(f"==============================================")

except Exception as e:
    print(f"Error processing output: {e}")
    # Copy raw output
    import shutil
    shutil.copy(f"{output_base}.json", output_file)
EOF

    rm -f "${OUTPUT_BASE}.json" "${OUTPUT_BASE}.xml" 2>/dev/null
    echo ""
    echo "Scan completed successfully"
    exit 0
fi

# Fallback: create empty result
echo '{"target":"'"$TARGET"'","hosts":[],"emails":[],"ips":[],"summary":{"total_findings":0},"error":"No results from any source"}' > "$OUTPUT_FILE"
echo "Scan completed with no results"
exit 0
