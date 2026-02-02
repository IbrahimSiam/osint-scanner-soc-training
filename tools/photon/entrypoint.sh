#!/bin/bash
# Photon entrypoint script - Web crawler for OSINT
# Arguments: $1 = target (URL/domain), $2 = output_file, $3 = depth (optional)

TARGET=$1
OUTPUT_FILE=$2
DEPTH=${3:-5}  # Increased depth for maximum data

if [ -z "$TARGET" ] || [ -z "$OUTPUT_FILE" ]; then
    echo '{"error": "Missing required arguments: target and output_file"}' > "${OUTPUT_FILE:-/output/error.json}"
    exit 1
fi

echo "=============================================="
echo "Photon - OSINT Web Crawler"
echo "=============================================="
echo "Target: $TARGET"
echo "Crawl Depth: $DEPTH"
echo ""

# Normalize target URL (add https:// if not present)
if [[ ! "$TARGET" =~ ^https?:// ]]; then
    TARGET="https://${TARGET}"
    echo "[*] Added https:// prefix: $TARGET"
fi

# Create temp directory for Photon output
PHOTON_OUTPUT="/output/photon_temp_$$"
mkdir -p "$PHOTON_OUTPUT"

echo "[*] Starting Photon crawl..."
echo "=============================================="

# Run Photon with MAXIMUM DATA options
# -u: target URL
# -l: crawl depth/level (increased)
# -t: threads (increased for faster crawling)
# -o: output directory
# --keys: extract secret keys (API keys, tokens)
# --dns: enumerate subdomains and DNS data
# -e json: export as JSON
# --wayback: also crawl wayback machine archives
# --clone: clone the website structure
python photon.py \
    -u "$TARGET" \
    -l "$DEPTH" \
    -t 10 \
    -o "$PHOTON_OUTPUT" \
    --keys \
    --dns \
    --wayback \
    -e json \
    --timeout 15 \
    2>&1

echo ""
echo "[*] Parsing Photon output..."

# Parse Photon output files into unified JSON
python3 << EOF
import json
import os
import re
from datetime import datetime
from pathlib import Path

target = "$TARGET"
output_file = "$OUTPUT_FILE"
photon_dir = "$PHOTON_OUTPUT"

result = {
    "target": target,
    "scan_time": datetime.now().isoformat(),
    "tool": "photon",
    "tool_version": "1.3.2",
    "crawl_depth": int("$DEPTH"),
    "emails_found": [],
    "urls_found": {
        "internal": [],
        "external": [],
        "with_params": []
    },
    "subdomains": [],
    "social_accounts": [],
    "javascript_files": [],
    "api_endpoints": [],
    "secrets_found": [],
    "files_found": {
        "documents": [],
        "images": [],
        "other": []
    },
    "dns_data": [],
    "summary": {}
}

def safe_read_file(filepath):
    """Safely read a file and return lines"""
    try:
        if os.path.exists(filepath):
            with open(filepath, 'r', errors='ignore') as f:
                return [line.strip() for line in f if line.strip()]
    except Exception as e:
        print(f"[!] Error reading {filepath}: {e}")
    return []

def safe_read_json(filepath):
    """Safely read a JSON file"""
    try:
        if os.path.exists(filepath):
            with open(filepath, 'r', errors='ignore') as f:
                return json.load(f)
    except Exception as e:
        print(f"[!] Error reading JSON {filepath}: {e}")
    return None

# Find the actual output directory (Photon creates subdirectory with domain name)
output_dirs = []
if os.path.exists(photon_dir):
    for item in os.listdir(photon_dir):
        item_path = os.path.join(photon_dir, item)
        if os.path.isdir(item_path):
            output_dirs.append(item_path)

# Use the first found directory or the base directory
scan_dir = output_dirs[0] if output_dirs else photon_dir

print(f"[*] Scanning directory: {scan_dir}")

# Parse internal URLs
internal_file = os.path.join(scan_dir, "internal.txt")
result["urls_found"]["internal"] = safe_read_file(internal_file)

# Parse external URLs
external_file = os.path.join(scan_dir, "external.txt")
result["urls_found"]["external"] = safe_read_file(external_file)

# Parse URLs with parameters (potential injection points)
fuzzable_file = os.path.join(scan_dir, "fuzzable.txt")
result["urls_found"]["with_params"] = safe_read_file(fuzzable_file)

# Parse emails
email_file = os.path.join(scan_dir, "email.txt")
emails = safe_read_file(email_file)
# Also try intel.txt which may contain emails
intel_file = os.path.join(scan_dir, "intel.txt")
intel_data = safe_read_file(intel_file)
# Extract emails from intel using regex
email_pattern = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
for line in intel_data:
    found_emails = email_pattern.findall(line)
    emails.extend(found_emails)
result["emails_found"] = list(set(emails))

# Parse subdomains
subdomain_file = os.path.join(scan_dir, "subdomains.txt")
result["subdomains"] = safe_read_file(subdomain_file)

# Parse JavaScript files
scripts_file = os.path.join(scan_dir, "scripts.txt")
result["javascript_files"] = safe_read_file(scripts_file)

# Parse secrets/keys
secrets_file = os.path.join(scan_dir, "keys.txt")
result["secrets_found"] = safe_read_file(secrets_file)

# Parse robots.txt findings
robots_file = os.path.join(scan_dir, "robots.txt")
robots_data = safe_read_file(robots_file)

# Parse files (documents, images, etc.)
files_file = os.path.join(scan_dir, "files.txt")
all_files = safe_read_file(files_file)
for f in all_files:
    f_lower = f.lower()
    if any(ext in f_lower for ext in ['.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.txt', '.csv']):
        result["files_found"]["documents"].append(f)
    elif any(ext in f_lower for ext in ['.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.webp']):
        result["files_found"]["images"].append(f)
    else:
        result["files_found"]["other"].append(f)

# Parse exported JSON if available
export_json = os.path.join(scan_dir, "exported.json")
exported = safe_read_json(export_json)
if exported:
    # Merge any additional data from exported JSON
    if "emails" in exported:
        result["emails_found"] = list(set(result["emails_found"] + exported.get("emails", [])))
    if "subdomains" in exported:
        result["subdomains"] = list(set(result["subdomains"] + exported.get("subdomains", [])))

# Extract social media accounts from all URLs
social_patterns = {
    "twitter": r'twitter\.com/([^/\s?]+)',
    "x": r'x\.com/([^/\s?]+)',
    "facebook": r'facebook\.com/([^/\s?]+)',
    "linkedin": r'linkedin\.com/(?:in|company)/([^/\s?]+)',
    "instagram": r'instagram\.com/([^/\s?]+)',
    "github": r'github\.com/([^/\s?]+)',
    "youtube": r'youtube\.com/(?:user|channel|c)/([^/\s?]+)',
    "tiktok": r'tiktok\.com/@?([^/\s?]+)',
    "pinterest": r'pinterest\.com/([^/\s?]+)',
    "reddit": r'reddit\.com/(?:user|r)/([^/\s?]+)'
}

all_urls = result["urls_found"]["internal"] + result["urls_found"]["external"]
social_found = {}
for url in all_urls:
    for platform, pattern in social_patterns.items():
        match = re.search(pattern, url, re.IGNORECASE)
        if match:
            username = match.group(1)
            if platform not in social_found:
                social_found[platform] = set()
            social_found[platform].add(username)

for platform, usernames in social_found.items():
    for username in usernames:
        result["social_accounts"].append({
            "platform": platform,
            "username": username,
            "url": f"https://{platform}.com/{username}" if platform != "linkedin" else f"https://linkedin.com/in/{username}"
        })

# Extract potential API endpoints
api_patterns = ['/api/', '/v1/', '/v2/', '/v3/', '/rest/', '/graphql', '/webhook']
for url in all_urls:
    for pattern in api_patterns:
        if pattern in url.lower():
            if url not in result["api_endpoints"]:
                result["api_endpoints"].append(url)
            break

# Build summary
result["summary"] = {
    "total_emails": len(result["emails_found"]),
    "total_internal_urls": len(result["urls_found"]["internal"]),
    "total_external_urls": len(result["urls_found"]["external"]),
    "total_fuzzable_urls": len(result["urls_found"]["with_params"]),
    "total_subdomains": len(result["subdomains"]),
    "total_social_accounts": len(result["social_accounts"]),
    "total_js_files": len(result["javascript_files"]),
    "total_api_endpoints": len(result["api_endpoints"]),
    "total_secrets": len(result["secrets_found"]),
    "total_documents": len(result["files_found"]["documents"]),
    "total_findings": (
        len(result["emails_found"]) +
        len(result["urls_found"]["internal"]) +
        len(result["urls_found"]["external"]) +
        len(result["subdomains"]) +
        len(result["secrets_found"])
    )
}

# Write output
with open(output_file, 'w') as f:
    json.dump(result, f, indent=2)

print("")
print("==============================================")
print("SCAN RESULTS SUMMARY")
print("==============================================")
print(f"Emails found:       {result['summary']['total_emails']}")
print(f"Internal URLs:      {result['summary']['total_internal_urls']}")
print(f"External URLs:      {result['summary']['total_external_urls']}")
print(f"Fuzzable URLs:      {result['summary']['total_fuzzable_urls']}")
print(f"Subdomains:         {result['summary']['total_subdomains']}")
print(f"Social accounts:    {result['summary']['total_social_accounts']}")
print(f"JavaScript files:   {result['summary']['total_js_files']}")
print(f"API endpoints:      {result['summary']['total_api_endpoints']}")
print(f"Secrets/Keys:       {result['summary']['total_secrets']}")
print(f"Documents:          {result['summary']['total_documents']}")
print("----------------------------------------------")
print(f"TOTAL FINDINGS:     {result['summary']['total_findings']}")
print("==============================================")

EOF

# Cleanup temp directory
rm -rf "$PHOTON_OUTPUT" 2>/dev/null || true

echo ""
echo "Scan completed successfully"
echo "Output saved to: $OUTPUT_FILE"
exit 0
