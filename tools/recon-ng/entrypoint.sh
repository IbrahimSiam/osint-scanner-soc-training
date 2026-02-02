#!/bin/bash
# Recon-ng entrypoint script
# Arguments: $1 = target (domain/IP), $2 = output_file, $3 = mode (optional: quick|full)

TARGET=$1
OUTPUT_FILE=$2
MODE=${3:-"full"}  # quick or full - default to full for comprehensive results

if [ -z "$TARGET" ] || [ -z "$OUTPUT_FILE" ]; then
    echo '{"error": "Missing required arguments: target and output_file"}' > "${OUTPUT_FILE:-/output/error.json}"
    exit 1
fi

echo "=============================================="
echo "Recon-ng - OSINT Reconnaissance Framework"
echo "=============================================="
echo "Target: $TARGET"
echo "Mode: $MODE"
echo ""

# Create workspace for this scan
WORKSPACE="osint_scan_$$"
TEMP_DIR="/tmp/recon_$$"
mkdir -p "$TEMP_DIR"

# ============================================
# Install modules from marketplace first
# ============================================
echo "[*] Installing required modules from marketplace..."

# Install ALL free modules (no API keys required)
echo "[*] Installing comprehensive module set..."
./recon-cli -w "$WORKSPACE" \
    -C "marketplace install recon/domains-hosts/hackertarget" \
    -C "marketplace install recon/domains-hosts/certificate_transparency" \
    -C "marketplace install recon/domains-contacts/whois_pocs" \
    -C "marketplace install recon/hosts-hosts/resolve" \
    -C "marketplace install recon/domains-hosts/threatminer" \
    -C "marketplace install recon/domains-hosts/bing_domain_web" \
    -C "marketplace install recon/domains-hosts/brute_hosts" \
    -C "marketplace install recon/domains-hosts/google_site_web" \
    -C "marketplace install recon/domains-hosts/threatcrowd" \
    -C "marketplace install recon/hosts-hosts/bing_ip" \
    -C "marketplace install recon/contacts-contacts/mailtester" \
    -C "marketplace install recon/domains-hosts/mx_spf_ip" \
    -C "marketplace install recon/domains-hosts/ssl_san" \
    -C "marketplace install recon/domains-hosts/netcraft" \
    -C "marketplace install recon/domains-hosts/builtwith" \
    -C "marketplace install recon/hosts-hosts/ssl_scan" \
    -C "marketplace install recon/domains-companies/pen" \
    -C "marketplace install recon/domains-vulnerabilities/xssed" \
    --no-analytics --no-version 2>/dev/null || true

echo "[+] Modules installed"
echo ""

# ============================================
# QUICK MODE MODULES (faster, essential recon)
# ============================================
QUICK_MODULES=(
    "recon/domains-hosts/hackertarget"
    "recon/domains-hosts/certificate_transparency"
    "recon/domains-contacts/whois_pocs"
)

# ============================================
# FULL MODE MODULES (MAXIMUM DATA - all free modules)
# ============================================
FULL_MODULES=(
    # Subdomain enumeration
    "recon/domains-hosts/hackertarget"
    "recon/domains-hosts/certificate_transparency"
    "recon/domains-hosts/threatminer"
    "recon/domains-hosts/bing_domain_web"
    "recon/domains-hosts/threatcrowd"
    "recon/domains-hosts/google_site_web"
    "recon/domains-hosts/brute_hosts"
    "recon/domains-hosts/mx_spf_ip"
    "recon/domains-hosts/ssl_san"
    "recon/domains-hosts/netcraft"
    "recon/domains-hosts/builtwith"
    # Contact discovery
    "recon/domains-contacts/whois_pocs"
    # Host resolution
    "recon/hosts-hosts/resolve"
    "recon/hosts-hosts/ssl_scan"
    # Vulnerability checks
    "recon/domains-vulnerabilities/xssed"
)

# Select modules based on mode
if [ "$MODE" = "full" ]; then
    MODULES=("${FULL_MODULES[@]}")
    echo "[*] Full mode: Running ${#MODULES[@]} modules"
else
    MODULES=("${QUICK_MODULES[@]}")
    echo "[*] Quick mode: Running ${#MODULES[@]} modules"
fi

# ============================================
# Add target to database
# ============================================
echo "[*] Adding target to database..."

# Determine if target is domain or IP
if [[ $TARGET =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    # It's an IP address
    TARGET_TYPE="ip"
    ./recon-cli -w "$WORKSPACE" \
        -C "db insert hosts $TARGET" \
        --no-analytics --no-version 2>/dev/null || true
else
    # It's a domain
    TARGET_TYPE="domain"
    ./recon-cli -w "$WORKSPACE" \
        -C "db insert domains $TARGET" \
        --no-analytics --no-version 2>/dev/null || true
fi

echo "[+] Target added as $TARGET_TYPE: $TARGET"
echo ""

# ============================================
# Run each module
# ============================================
for MODULE in "${MODULES[@]}"; do
    echo "[*] Running module: $MODULE"

    # Run module with source set to target
    ./recon-cli -w "$WORKSPACE" \
        -m "$MODULE" \
        -o "SOURCE=$TARGET" \
        -x \
        --no-analytics --no-version 2>&1 | tee -a "$TEMP_DIR/module_output.log" || true

    echo "[+] Module completed: $MODULE"
    echo ""
done

# ============================================
# Export results
# ============================================
echo "[*] Exporting results..."

# Export hosts to JSON (include module that found the host)
HOSTS_FILE="$TEMP_DIR/hosts.json"
./recon-cli -w "$WORKSPACE" \
    -C "db query select host, ip_address, module from hosts" \
    --no-analytics --no-version > "$TEMP_DIR/hosts_raw.txt" 2>/dev/null || true

# Export contacts to JSON (include module that found the contact)
CONTACTS_FILE="$TEMP_DIR/contacts.json"
./recon-cli -w "$WORKSPACE" \
    -C "db query select first_name, last_name, email, title, module from contacts" \
    --no-analytics --no-version > "$TEMP_DIR/contacts_raw.txt" 2>/dev/null || true

# ============================================
# Parse results into structured JSON
# ============================================
python3 << EOF
import json
import re
import os
from datetime import datetime

target = "$TARGET"
target_type = "$TARGET_TYPE"
mode = "$MODE"
temp_dir = "$TEMP_DIR"
output_file = "$OUTPUT_FILE"
modules_run = ${#MODULES[@]}

hosts = []
contacts = []
raw_data = []

# Parse hosts from raw output
hosts_file = os.path.join(temp_dir, "hosts_raw.txt")
if os.path.exists(hosts_file):
    with open(hosts_file, 'r') as f:
        for line in f:
            line = line.strip()
            # Skip header/separator lines
            if not line or line.startswith('-') or line.startswith('+') or 'host' in line.lower() and 'ip_address' in line.lower():
                continue
            # Parse pipe-separated values: | host | ip_address | module |
            parts = [p.strip() for p in line.split('|') if p.strip()]
            if len(parts) >= 2:
                host = parts[0]
                ip = parts[1] if parts[1] != 'None' else None
                module = parts[2] if len(parts) > 2 and parts[2] != 'None' else 'recon-ng'
                # Extract just the module name from full path
                if module and '/' in module:
                    module = module.split('/')[-1]
                if host and host != 'host':
                    hosts.append({
                        "hostname": host,
                        "ip_address": ip,
                        "source": module
                    })

# Parse contacts from raw output
contacts_file = os.path.join(temp_dir, "contacts_raw.txt")
if os.path.exists(contacts_file):
    with open(contacts_file, 'r') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('-') or line.startswith('+') or 'first_name' in line.lower():
                continue
            parts = [p.strip() for p in line.split('|') if p.strip()]
            if len(parts) >= 3:
                first_name = parts[0] if parts[0] != 'None' else None
                last_name = parts[1] if len(parts) > 1 and parts[1] != 'None' else None
                email = parts[2] if len(parts) > 2 and parts[2] != 'None' else None
                title = parts[3] if len(parts) > 3 and parts[3] != 'None' else None
                module = parts[4] if len(parts) > 4 and parts[4] != 'None' else 'recon-ng'
                # Extract just the module name from full path
                if module and '/' in module:
                    module = module.split('/')[-1]
                if email or first_name or last_name:
                    contacts.append({
                        "first_name": first_name,
                        "last_name": last_name,
                        "email": email,
                        "title": title,
                        "source": module
                    })

# Parse module output for additional data
module_log = os.path.join(temp_dir, "module_output.log")
if os.path.exists(module_log):
    with open(module_log, 'r') as f:
        content = f.read()
        # Extract any found hosts/subdomains from module output
        # Pattern: domain.example.com or IP addresses
        domain_pattern = re.findall(r'\b([a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}\b', content)
        ip_pattern = re.findall(r'\b(?:\d{1,3}\.){3}\d{1,3}\b', content)

        # Add unique findings not already in hosts
        existing_hosts = set(h.get('hostname', '').lower() for h in hosts)
        for domain in domain_pattern:
            if domain.lower() not in existing_hosts and target.lower() in domain.lower():
                hosts.append({"hostname": domain, "ip_address": None, "source": "log_parsing"})
                existing_hosts.add(domain.lower())

# Remove duplicates while preserving order
seen_hosts = set()
unique_hosts = []
for h in hosts:
    key = (h.get('hostname', '').lower(), h.get('ip_address', ''))
    if key not in seen_hosts:
        seen_hosts.add(key)
        unique_hosts.append(h)

seen_contacts = set()
unique_contacts = []
for c in contacts:
    key = (c.get('email', '').lower() if c.get('email') else '', c.get('first_name', ''), c.get('last_name', ''))
    if key not in seen_contacts:
        seen_contacts.add(key)
        unique_contacts.append(c)

# Build final output
output = {
    "target": target,
    "target_type": target_type,
    "scan_mode": mode,
    "scan_time": datetime.now().isoformat(),
    "tool": "recon-ng",
    "modules_run": modules_run,
    "hosts": unique_hosts,
    "contacts": unique_contacts,
    "summary": {
        "hosts_found": len(unique_hosts),
        "contacts_found": len(unique_contacts),
        "total_findings": len(unique_hosts) + len(unique_contacts)
    }
}

# Write output
with open(output_file, 'w') as f:
    json.dump(output, f, indent=2)

print("")
print("==============================================")
print("SCAN RESULTS SUMMARY")
print("==============================================")
print(f"Hosts found:    {len(unique_hosts)}")
print(f"Contacts found: {len(unique_contacts)}")
print("----------------------------------------------")
print(f"TOTAL:          {len(unique_hosts) + len(unique_contacts)} findings")
print("==============================================")
EOF

# Cleanup temp files
rm -rf "$TEMP_DIR" 2>/dev/null || true

# Cleanup workspace
./recon-cli -w "$WORKSPACE" \
    -C "workspaces remove $WORKSPACE" \
    --no-analytics --no-version 2>/dev/null || true

echo ""
echo "Scan completed successfully"
exit 0
