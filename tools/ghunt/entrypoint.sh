#!/bin/bash
# GHunt entrypoint script - Google Account OSINT
# Arguments: $1 = target (email), $2 = output_file

EMAIL=$1
OUTPUT_FILE=$2

if [ -z "$EMAIL" ] || [ -z "$OUTPUT_FILE" ]; then
    echo '{"error": "Missing required arguments: email and output_file"}' > "${OUTPUT_FILE:-/output/error.json}"
    exit 1
fi

echo "=============================================="
echo "GHunt - Google Account OSINT"
echo "=============================================="
echo "Target Email: $EMAIL"
echo ""

# Check if it's a Gmail address
if [[ ! "$EMAIL" =~ @gmail\.com$ ]] && [[ ! "$EMAIL" =~ @googlemail\.com$ ]]; then
    echo "[!] Warning: GHunt works best with Gmail addresses"
fi

# Check for credentials file
CREDS_FILE="/config/ghunt_creds.json"
if [ ! -f "$CREDS_FILE" ]; then
    echo "[!] No GHunt credentials found at $CREDS_FILE"
    echo "[*] Running in limited mode (public data only)"
fi

# Create temp output directory
TEMP_DIR="/tmp/ghunt_$$"
mkdir -p "$TEMP_DIR"

echo "[*] Starting GHunt scan..."
echo "=============================================="

# Run GHunt email module
# GHunt 2.x outputs JSON to file when using --json <filename>
ghunt email "$EMAIL" --json "$TEMP_DIR/ghunt_output.json" 2>&1 | tee "$TEMP_DIR/ghunt_log.txt"

# Check if JSON was created
if [ ! -f "$TEMP_DIR/ghunt_output.json" ]; then
    echo "[!] No JSON output - GHunt may need credentials"
    # Copy log as fallback
    cp "$TEMP_DIR/ghunt_log.txt" "$TEMP_DIR/ghunt_output.txt" 2>/dev/null || true
fi

# Parse GHunt output into our unified format
python3 << EOF
import json
import re
import os
from datetime import datetime

email = "$EMAIL"
output_file = "$OUTPUT_FILE"
temp_dir = "$TEMP_DIR"

result = {
    "target": email,
    "scan_time": datetime.now().isoformat(),
    "tool": "ghunt",
    "tool_version": "2.0",
    "google_account": {
        "email": email,
        "exists": False,
        "name": None,
        "profile_photo": None,
        "last_updated": None,
        "gaia_id": None,
    },
    "youtube": {
        "channel_found": False,
        "channel_url": None,
        "channel_name": None,
    },
    "google_maps": {
        "reviews_found": False,
        "review_count": 0,
        "reviews": [],
    },
    "google_calendar": {
        "public_calendars": [],
    },
    "linked_services": [],
    "profile_photos": [],
    "summary": {}
}

# Try to parse GHunt JSON output
json_file_path = os.path.join(temp_dir, "ghunt_output.json")
log_file_path = os.path.join(temp_dir, "ghunt_log.txt")

try:
    ghunt_data = None
    content = ""

    # First try to read the JSON file directly
    if os.path.exists(json_file_path):
        try:
            with open(json_file_path, 'r') as f:
                ghunt_data = json.load(f)
            print(f"[*] Loaded GHunt JSON output")
        except json.JSONDecodeError as e:
            print(f"[!] Failed to parse JSON file: {e}")

    # Read log file for text parsing
    if os.path.exists(log_file_path):
        with open(log_file_path, 'r') as f:
            content = f.read()

    # Process GHunt JSON data if available
    if ghunt_data:
        try:
            # Handle GHunt 2.x JSON structure
            # GHunt outputs: {"emails": {"email@gmail.com": {...}}}
            if "emails" in ghunt_data and email.lower() in [k.lower() for k in ghunt_data.get("emails", {}).keys()]:
                email_data = ghunt_data["emails"].get(email, ghunt_data["emails"].get(email.lower(), {}))

                # Check if account exists
                if email_data.get("personId") or email_data.get("gaiaId"):
                    result["google_account"]["exists"] = True
                    result["google_account"]["gaia_id"] = email_data.get("personId") or email_data.get("gaiaId")

                # Get profile info
                profile = email_data.get("profile", {})
                if profile:
                    result["google_account"]["exists"] = True
                    result["google_account"]["name"] = profile.get("fullName") or profile.get("name")
                    result["google_account"]["profile_photo"] = profile.get("profilePictureUrl") or profile.get("photo")

                # YouTube
                youtube = email_data.get("youtube", {})
                if youtube and youtube.get("channelUrl"):
                    result["youtube"]["channel_found"] = True
                    result["youtube"]["channel_url"] = youtube.get("channelUrl")
                    result["youtube"]["channel_name"] = youtube.get("channelName")

                # Maps
                maps = email_data.get("maps", {})
                if maps and maps.get("reviews"):
                    result["google_maps"]["reviews_found"] = True
                    result["google_maps"]["review_count"] = len(maps["reviews"])
                    result["google_maps"]["reviews"] = maps["reviews"][:10]

            # Alternative structure - flat profile/account
            elif "profile" in ghunt_data or "account" in ghunt_data:
                profile = ghunt_data.get("profile", ghunt_data.get("account", {}))
                result["google_account"]["exists"] = True
                result["google_account"]["name"] = profile.get("name", profile.get("displayName"))
                result["google_account"]["profile_photo"] = profile.get("profilePhoto", profile.get("photo"))
                result["google_account"]["gaia_id"] = profile.get("gaiaId", profile.get("id"))
                result["google_account"]["last_updated"] = profile.get("lastUpdated")

            # Parse YouTube data
            if "youtube" in ghunt_data:
                yt = ghunt_data["youtube"]
                if yt:
                    result["youtube"]["channel_found"] = True
                    result["youtube"]["channel_url"] = yt.get("url", yt.get("channelUrl"))
                    result["youtube"]["channel_name"] = yt.get("name", yt.get("channelName"))

            # Parse Maps reviews
            if "maps" in ghunt_data:
                maps = ghunt_data["maps"]
                if maps.get("reviews"):
                    result["google_maps"]["reviews_found"] = True
                    result["google_maps"]["review_count"] = len(maps["reviews"])
                    result["google_maps"]["reviews"] = maps["reviews"][:10]  # Limit to 10

            # Parse Calendar
            if "calendar" in ghunt_data:
                result["google_calendar"]["public_calendars"] = ghunt_data["calendar"]

            # Parse linked services
            if "services" in ghunt_data:
                result["linked_services"] = ghunt_data["services"]

        except json.JSONDecodeError:
            pass

    # Fallback: parse text output
    if not result["google_account"]["exists"]:
        # Look for common patterns in text output
        if "Name:" in content or "name:" in content:
            name_match = re.search(r'[Nn]ame:\s*(.+)', content)
            if name_match:
                result["google_account"]["exists"] = True
                result["google_account"]["name"] = name_match.group(1).strip()

        if "Profile photo:" in content or "profile_photo" in content:
            photo_match = re.search(r'[Pp]rofile.?photo[:\s]+(\S+)', content)
            if photo_match:
                result["google_account"]["profile_photo"] = photo_match.group(1)

        if "YouTube" in content or "youtube" in content:
            yt_match = re.search(r'youtube\.com/channel/([^\s]+)', content, re.IGNORECASE)
            if yt_match:
                result["youtube"]["channel_found"] = True
                result["youtube"]["channel_url"] = f"https://youtube.com/channel/{yt_match.group(1)}"

        if "Gaia ID" in content or "gaia" in content.lower():
            gaia_match = re.search(r'[Gg]aia.?[Ii][Dd][:\s]+(\d+)', content)
            if gaia_match:
                result["google_account"]["gaia_id"] = gaia_match.group(1)
                result["google_account"]["exists"] = True

except Exception as e:
    print(f"[!] Error parsing output: {e}")

# Build summary
findings = 0
if result["google_account"]["exists"]:
    findings += 1
if result["google_account"]["name"]:
    findings += 1
if result["google_account"]["profile_photo"]:
    findings += 1
if result["youtube"]["channel_found"]:
    findings += 1
if result["google_maps"]["reviews_found"]:
    findings += result["google_maps"]["review_count"]
if result["google_calendar"]["public_calendars"]:
    findings += len(result["google_calendar"]["public_calendars"])
findings += len(result["linked_services"])

result["summary"] = {
    "account_found": result["google_account"]["exists"],
    "has_name": bool(result["google_account"]["name"]),
    "has_photo": bool(result["google_account"]["profile_photo"]),
    "has_youtube": result["youtube"]["channel_found"],
    "has_maps_reviews": result["google_maps"]["reviews_found"],
    "maps_review_count": result["google_maps"]["review_count"],
    "calendar_count": len(result["google_calendar"]["public_calendars"]),
    "linked_services_count": len(result["linked_services"]),
    "total_findings": findings,
}

# Write output
with open(output_file, 'w') as f:
    json.dump(result, f, indent=2)

print("")
print("==============================================")
print("GHUNT SCAN RESULTS")
print("==============================================")
print(f"Account Found:      {'Yes' if result['google_account']['exists'] else 'No'}")
print(f"Name:               {result['google_account']['name'] or 'N/A'}")
print(f"Profile Photo:      {'Yes' if result['google_account']['profile_photo'] else 'No'}")
print(f"YouTube Channel:    {'Yes' if result['youtube']['channel_found'] else 'No'}")
print(f"Maps Reviews:       {result['google_maps']['review_count']}")
print(f"Public Calendars:   {len(result['google_calendar']['public_calendars'])}")
print(f"Linked Services:    {len(result['linked_services'])}")
print("----------------------------------------------")
print(f"TOTAL FINDINGS:     {result['summary']['total_findings']}")
print("==============================================")

EOF

# Cleanup
rm -rf "$TEMP_DIR" 2>/dev/null || true

echo ""
echo "Scan completed successfully"
echo "Output saved to: $OUTPUT_FILE"
exit 0
