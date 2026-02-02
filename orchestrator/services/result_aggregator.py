"""
OSINT Unified Scanner - Result Aggregator
Parses, normalizes, and aggregates results from all OSINT tools.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from uuid import UUID

from loguru import logger

from config.settings import settings
from models.enums import ToolName


class ResultAggregator:
    """
    Aggregates and normalizes results from different OSINT tools.
    Provides deduplication and categorization.
    """

    # Result categories
    CATEGORIES = [
        "emails",
        "profiles",
        "domains",
        "hosts",
        "ips",
        "urls",
        "usernames",
        "other",
    ]

    def __init__(self):
        pass

    def get_aggregated_results(self, scan_id: UUID) -> Dict[str, Any]:
        """
        Load and aggregate all tool results for a scan.

        Returns a dict with:
        - categories: Deduplicated results by category
        - raw_tools: Per-tool result summaries
        - metadata: Scan metadata
        """
        results_dir = Path(settings.results_dir) / str(scan_id)

        if not results_dir.exists():
            return self._empty_results()

        # Load all tool results
        raw_results = {}
        for tool in ToolName:
            tool_file = results_dir / f"{tool.value}.json"
            if tool_file.exists():
                try:
                    with open(tool_file, "r") as f:
                        raw_results[tool.value] = json.load(f)
                except Exception as e:
                    logger.warning(f"Failed to load results for {tool.value}: {e}")
                    raw_results[tool.value] = {"error": str(e)}

        # Aggregate by category
        aggregated = {cat: [] for cat in self.CATEGORIES}

        for tool_name, data in raw_results.items():
            tool_results = self._parse_tool_results(tool_name, data)
            for category, items in tool_results.items():
                if category in aggregated:
                    aggregated[category].extend(items)

        # Deduplicate
        for category in aggregated:
            aggregated[category] = self._deduplicate(aggregated[category])

        # Build tool summaries
        tool_summaries = {}
        for tool_name, data in raw_results.items():
            tool_summaries[tool_name] = {
                "has_results": bool(data) and "error" not in data,
                "result_count": self._count_results(data),
                "error": data.get("error") if isinstance(data, dict) else None,
            }

        return {
            "categories": aggregated,
            "raw_tools": tool_summaries,
            "total_findings": sum(len(items) for items in aggregated.values()),
        }

    def get_tool_results(self, scan_id: UUID, tool: str) -> Optional[Dict[str, Any]]:
        """Get raw results for a specific tool."""
        results_file = Path(settings.results_dir) / str(scan_id) / f"{tool}.json"

        if not results_file.exists():
            return None

        try:
            with open(results_file, "r") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load tool results: {e}")
            return None

    def _parse_tool_results(self, tool_name: str, data: Any) -> Dict[str, List[Dict]]:
        """Parse tool-specific output format into normalized categories."""
        results = {cat: [] for cat in self.CATEGORIES}

        if not data or isinstance(data, dict) and "error" in data:
            return results

        try:
            if tool_name == "theharvester":
                results = self._parse_theharvester(data)
            elif tool_name == "sherlock":
                results = self._parse_sherlock(data)
            elif tool_name == "holehe":
                results = self._parse_holehe(data)
            elif tool_name == "spiderfoot":
                results = self._parse_spiderfoot(data)
            elif tool_name == "social_analyzer":
                results = self._parse_social_analyzer(data)
            elif tool_name == "photon":
                results = self._parse_photon(data)
            elif tool_name == "recon_ng":
                results = self._parse_recon_ng(data)
            elif tool_name == "amass":
                results = self._parse_amass(data)
            elif tool_name == "h8mail":
                results = self._parse_h8mail(data)
            else:
                # Generic parsing
                results = self._parse_generic(data)
        except Exception as e:
            logger.warning(f"Failed to parse {tool_name} results: {e}")

        return results

    def _parse_theharvester(self, data: Dict) -> Dict[str, List[Dict]]:
        """Parse theHarvester output."""
        results = {cat: [] for cat in self.CATEGORIES}

        # Emails
        for email in data.get("emails", []):
            results["emails"].append({
                "value": email,
                "source": "theharvester",
                "type": "email",
            })

        # Hosts/Subdomains
        for host in data.get("hosts", []):
            results["hosts"].append({
                "value": host,
                "source": "theharvester",
                "type": "hostname",
            })

        # IPs
        for ip in data.get("ips", []):
            results["ips"].append({
                "value": ip,
                "source": "theharvester",
                "type": "ip_address",
            })

        # URLs
        for url in data.get("urls", []):
            results["urls"].append({
                "value": url,
                "source": "theharvester",
                "type": "url",
            })

        return results

    def _parse_sherlock(self, data: Any) -> Dict[str, List[Dict]]:
        """Parse Sherlock output."""
        results = {cat: [] for cat in self.CATEGORIES}

        if isinstance(data, dict):
            # Sherlock outputs username -> site list
            username = data.get("username", "")
            sites = data.get("sites", data.get("results", []))

            if isinstance(sites, list):
                for site in sites:
                    if isinstance(site, dict):
                        results["profiles"].append({
                            "value": site.get("url", site.get("site", "")),
                            "source": "sherlock",
                            "type": "social_profile",
                            "username": username,
                            "site_name": site.get("site", site.get("name", "")),
                            "status": site.get("status", "found"),
                        })
                    elif isinstance(site, str):
                        results["profiles"].append({
                            "value": site,
                            "source": "sherlock",
                            "type": "social_profile",
                            "username": username,
                        })
            elif isinstance(sites, dict):
                for site_name, site_data in sites.items():
                    if isinstance(site_data, dict) and site_data.get("status") == "Claimed":
                        results["profiles"].append({
                            "value": site_data.get("url_user", ""),
                            "source": "sherlock",
                            "type": "social_profile",
                            "username": username,
                            "site_name": site_name,
                        })

        return results

    def _parse_holehe(self, data: Any) -> Dict[str, List[Dict]]:
        """Parse Holehe output - includes ALL checked sites (found and not found)."""
        results = {cat: [] for cat in self.CATEGORIES}

        email = ""
        sites = []

        if isinstance(data, dict):
            email = data.get("email", "")
            sites = data.get("sites", data.get("results", []))
        elif isinstance(data, list):
            sites = data

        for site in sites:
            if isinstance(site, dict):
                site_name = site.get("name", site.get("site", ""))
                exists = site.get("exists", site.get("used", False))
                status = site.get("status", "registered" if exists else "not_registered")

                # Include ALL sites - both found and not found
                # This is valuable OSINT data showing where the email IS and ISN'T registered
                results["profiles"].append({
                    "value": site_name,
                    "source": "holehe",
                    "type": "email_registration",
                    "email": email,
                    "exists": exists,
                    "status": status,
                    "email_recovery": site.get("emailrecovery"),
                    "phone_recovery": site.get("phoneNumber"),
                })

        return results

    def _parse_spiderfoot(self, data: Any) -> Dict[str, List[Dict]]:
        """Parse SpiderFoot output - handles both wrapped and direct formats."""
        results = {cat: [] for cat in self.CATEGORIES}

        # Extract items list from various formats
        items = []
        if isinstance(data, list):
            # Direct list format (old SpiderFoot output)
            items = data
        elif isinstance(data, dict):
            # New wrapped format: {"target": "...", "results": [...], "categorized": {...}}
            if "results" in data and isinstance(data["results"], list):
                items = data["results"]
            # Also check for categorized data (pre-parsed by entrypoint)
            elif "categorized" in data and isinstance(data["categorized"], dict):
                for cat_name, cat_items in data["categorized"].items():
                    for item in cat_items:
                        if isinstance(item, dict):
                            items.append({
                                "type": cat_name,
                                "data": item.get("data", ""),
                                "module": item.get("module", "unknown"),
                                "source": item.get("source", ""),
                            })
            # Fallback: direct category keys
            else:
                for category in ["emails", "ips", "domains", "hosts", "urls"]:
                    for item in data.get(category, []):
                        if isinstance(item, str):
                            results[category].append({
                                "value": item,
                                "source": "spiderfoot",
                                "type": category[:-1],
                            })
                return results

        # Process items list
        for item in items:
            if not isinstance(item, dict):
                continue

            item_type = item.get("type", "")
            value = item.get("data", item.get("value", ""))
            module = item.get("module", "spiderfoot")

            # Skip empty values
            if not value:
                continue

            # Categorize by type
            item_type_lower = item_type.lower()

            if "email" in item_type_lower:
                results["emails"].append({
                    "value": value,
                    "source": f"spiderfoot:{module}",
                    "type": item_type,
                    "module": module,
                })
            elif "ip" in item_type_lower or "internet" in item_type_lower:
                results["ips"].append({
                    "value": value,
                    "source": f"spiderfoot:{module}",
                    "type": item_type,
                    "module": module,
                })
            elif "domain" in item_type_lower or "dns" in item_type_lower or "host" in item_type_lower:
                results["domains"].append({
                    "value": value,
                    "source": f"spiderfoot:{module}",
                    "type": item_type,
                    "module": module,
                })
            elif "url" in item_type_lower or "web" in item_type_lower:
                results["urls"].append({
                    "value": value,
                    "source": f"spiderfoot:{module}",
                    "type": item_type,
                    "module": module,
                })
            elif "social" in item_type_lower or "profile" in item_type_lower or "account" in item_type_lower:
                results["profiles"].append({
                    "value": value,
                    "source": f"spiderfoot:{module}",
                    "type": item_type,
                    "module": module,
                })
            elif "username" in item_type_lower:
                results["usernames"].append({
                    "value": value,
                    "source": f"spiderfoot:{module}",
                    "type": item_type,
                    "module": module,
                })
            else:
                # All other types (PGP keys, names, organizations, etc.)
                results["other"].append({
                    "value": value,
                    "source": f"spiderfoot:{module}",
                    "type": item_type,
                    "module": module,
                })

        return results

    def _parse_social_analyzer(self, data: Any) -> Dict[str, List[Dict]]:
        """Parse Social Analyzer output."""
        results = {cat: [] for cat in self.CATEGORIES}

        username = ""
        profiles = []

        if isinstance(data, dict):
            username = data.get("username", "")
            profiles = data.get("profiles", data.get("results", []))
        elif isinstance(data, list):
            profiles = data

        for profile in profiles:
            if isinstance(profile, dict):
                results["profiles"].append({
                    "value": profile.get("url", profile.get("link", "")),
                    "source": "social_analyzer",
                    "type": "social_profile",
                    "username": username,
                    "site_name": profile.get("site", profile.get("name", "")),
                    "metadata": profile.get("metadata", {}),
                })
            elif isinstance(profile, str):
                results["profiles"].append({
                    "value": profile,
                    "source": "social_analyzer",
                    "type": "social_profile",
                    "username": username,
                })

        return results

    def _parse_photon(self, data: Any) -> Dict[str, List[Dict]]:
        """Parse Photon web crawler output."""
        results = {cat: [] for cat in self.CATEGORIES}

        if not isinstance(data, dict):
            return results

        # Emails
        for email in data.get("emails_found", []):
            results["emails"].append({
                "value": email,
                "source": "photon",
                "type": "email",
            })

        # Internal URLs
        for url in data.get("urls_found", {}).get("internal", []):
            results["urls"].append({
                "value": url,
                "source": "photon",
                "type": "internal_url",
            })

        # External URLs
        for url in data.get("urls_found", {}).get("external", []):
            results["urls"].append({
                "value": url,
                "source": "photon",
                "type": "external_url",
            })

        # Fuzzable URLs (with parameters - potential injection points)
        for url in data.get("urls_found", {}).get("with_params", []):
            results["urls"].append({
                "value": url,
                "source": "photon",
                "type": "fuzzable_url",
                "has_params": True,
            })

        # Subdomains
        for subdomain in data.get("subdomains", []):
            results["domains"].append({
                "value": subdomain,
                "source": "photon",
                "type": "subdomain",
            })

        # Social accounts
        for account in data.get("social_accounts", []):
            if isinstance(account, dict):
                results["profiles"].append({
                    "value": account.get("url", ""),
                    "source": "photon",
                    "type": "social_profile",
                    "platform": account.get("platform", ""),
                    "username": account.get("username", ""),
                })

        # JavaScript files
        for js_file in data.get("javascript_files", []):
            results["urls"].append({
                "value": js_file,
                "source": "photon",
                "type": "javascript_file",
            })

        # API endpoints
        for endpoint in data.get("api_endpoints", []):
            results["urls"].append({
                "value": endpoint,
                "source": "photon",
                "type": "api_endpoint",
            })

        # Secrets/Keys found
        for secret in data.get("secrets_found", []):
            results["other"].append({
                "value": secret,
                "source": "photon",
                "type": "secret_key",
            })

        # Documents (PDFs, DOCs, etc.)
        for doc in data.get("files_found", {}).get("documents", []):
            results["urls"].append({
                "value": doc,
                "source": "photon",
                "type": "document",
            })

        # Images
        for img in data.get("files_found", {}).get("images", []):
            results["urls"].append({
                "value": img,
                "source": "photon",
                "type": "image",
            })

        # Other files
        for f in data.get("files_found", {}).get("other", []):
            results["urls"].append({
                "value": f,
                "source": "photon",
                "type": "file",
            })

        # DNS data
        for dns in data.get("dns_data", []):
            results["domains"].append({
                "value": dns if isinstance(dns, str) else str(dns),
                "source": "photon",
                "type": "dns_record",
            })

        return results

    def _parse_recon_ng(self, data: Any) -> Dict[str, List[Dict]]:
        """Parse Recon-ng output."""
        results = {cat: [] for cat in self.CATEGORIES}

        if not isinstance(data, dict):
            return results

        # Emails/Contacts
        for contact in data.get("contacts", []):
            if isinstance(contact, dict):
                email = contact.get("email", "")
                if email:
                    results["emails"].append({
                        "value": email,
                        "source": "recon_ng",
                        "type": "email",
                        "first_name": contact.get("first_name", ""),
                        "last_name": contact.get("last_name", ""),
                    })
            elif isinstance(contact, str) and "@" in contact:
                results["emails"].append({
                    "value": contact,
                    "source": "recon_ng",
                    "type": "email",
                })

        # Hosts/Subdomains
        for host in data.get("hosts", []):
            if isinstance(host, dict):
                hostname = host.get("host", host.get("hostname", ""))
                ip = host.get("ip_address", host.get("ip", ""))
                if hostname:
                    results["hosts"].append({
                        "value": hostname,
                        "source": "recon_ng",
                        "type": "hostname",
                        "ip_address": ip,
                    })
                if ip:
                    results["ips"].append({
                        "value": ip,
                        "source": "recon_ng",
                        "type": "ip_address",
                    })
            elif isinstance(host, str):
                results["hosts"].append({
                    "value": host,
                    "source": "recon_ng",
                    "type": "hostname",
                })

        # Domains
        for domain in data.get("domains", []):
            results["domains"].append({
                "value": domain if isinstance(domain, str) else domain.get("domain", str(domain)),
                "source": "recon_ng",
                "type": "domain",
            })

        # Ports
        for port in data.get("ports", []):
            if isinstance(port, dict):
                results["other"].append({
                    "value": f"{port.get('host', '')}:{port.get('port', '')}",
                    "source": "recon_ng",
                    "type": "open_port",
                    "service": port.get("service", ""),
                })

        # Vulnerabilities
        for vuln in data.get("vulnerabilities", []):
            results["other"].append({
                "value": vuln if isinstance(vuln, str) else vuln.get("name", str(vuln)),
                "source": "recon_ng",
                "type": "vulnerability",
            })

        return results

    def _parse_amass(self, data: Any) -> Dict[str, List[Dict]]:
        """Parse Amass subdomain enumeration output."""
        results = {cat: [] for cat in self.CATEGORIES}

        if not isinstance(data, dict):
            return results

        # Subdomains discovered
        for subdomain in data.get("subdomains", []):
            if isinstance(subdomain, dict):
                name = subdomain.get("name", subdomain.get("subdomain", ""))
                ip = subdomain.get("ip", subdomain.get("address", ""))
                if name:
                    results["domains"].append({
                        "value": name,
                        "source": "amass",
                        "type": "subdomain",
                        "ip_address": ip,
                        "sources": subdomain.get("sources", []),
                    })
                if ip:
                    results["ips"].append({
                        "value": ip,
                        "source": "amass",
                        "type": "ip_address",
                    })
            elif isinstance(subdomain, str):
                results["domains"].append({
                    "value": subdomain,
                    "source": "amass",
                    "type": "subdomain",
                })

        # Direct domain list
        for domain in data.get("domains", []):
            results["domains"].append({
                "value": domain if isinstance(domain, str) else str(domain),
                "source": "amass",
                "type": "domain",
            })

        # IP addresses
        for ip in data.get("ips", data.get("addresses", [])):
            results["ips"].append({
                "value": ip if isinstance(ip, str) else str(ip),
                "source": "amass",
                "type": "ip_address",
            })

        # ASN information
        for asn in data.get("asns", []):
            if isinstance(asn, dict):
                results["other"].append({
                    "value": f"AS{asn.get('asn', '')} - {asn.get('description', '')}",
                    "source": "amass",
                    "type": "asn",
                    "asn": asn.get("asn"),
                    "description": asn.get("description", ""),
                })

        return results

    def _parse_h8mail(self, data: Any) -> Dict[str, List[Dict]]:
        """Parse h8mail email breach hunting output."""
        results = {cat: [] for cat in self.CATEGORIES}

        if not isinstance(data, dict):
            return results

        email = data.get("target", "")

        # Add the target email
        if email:
            results["emails"].append({
                "value": email,
                "source": "h8mail",
                "type": "email",
                "breach_checked": True,
            })

        # Breaches found
        for breach in data.get("breaches", []):
            if isinstance(breach, dict):
                breach_name = breach.get("breach_name", breach.get("name", "Unknown"))
                source = breach.get("source", "h8mail")
                results["other"].append({
                    "value": f"Breach: {breach_name}",
                    "source": f"h8mail:{source}",
                    "type": "data_breach",
                    "email": email,
                    "breach_name": breach_name,
                    "breach_data": breach.get("data", ""),
                })

        # Leaked passwords (SENSITIVE - redact actual passwords)
        for leaked in data.get("leaked_passwords", []):
            if isinstance(leaked, dict):
                # Redact actual password for security
                has_password = bool(leaked.get("data"))
                results["other"].append({
                    "value": f"Leaked credential from {leaked.get('breach_name', 'Unknown')}",
                    "source": "h8mail",
                    "type": "leaked_credential",
                    "email": email,
                    "breach_name": leaked.get("breach_name", "Unknown"),
                    "has_password": has_password,
                    # Don't include actual password in aggregated results for security
                    "warning": "Credential found - see raw tool output for details",
                })

        # Related emails discovered
        for related in data.get("related_emails", []):
            results["emails"].append({
                "value": related,
                "source": "h8mail",
                "type": "related_email",
                "discovered_from": email,
            })

        # Sources checked
        for source in data.get("sources_checked", []):
            results["other"].append({
                "value": f"Source checked: {source}",
                "source": "h8mail",
                "type": "breach_source",
                "email": email,
            })

        return results

    def _parse_generic(self, data: Any) -> Dict[str, List[Dict]]:
        """Generic parser for unknown tool formats."""
        results = {cat: [] for cat in self.CATEGORIES}

        if isinstance(data, list):
            for item in data:
                results["other"].append({
                    "value": str(item) if not isinstance(item, dict) else item.get("value", str(item)),
                    "source": "unknown",
                    "type": "unknown",
                })
        elif isinstance(data, dict):
            for key, value in data.items():
                if isinstance(value, list):
                    for item in value:
                        results["other"].append({
                            "value": str(item) if not isinstance(item, dict) else item.get("value", str(item)),
                            "source": "unknown",
                            "type": key,
                        })

        return results

    def _deduplicate(self, items: List[Dict]) -> List[Dict]:
        """Remove duplicate items based on value."""
        seen = set()
        unique = []

        for item in items:
            value = item.get("value", "")
            if value and value not in seen:
                seen.add(value)
                unique.append(item)

        return unique

    def _count_results(self, data: Any) -> int:
        """Count results in tool output."""
        if not data or isinstance(data, dict) and "error" in data:
            return 0

        if isinstance(data, list):
            return len(data)

        if isinstance(data, dict):
            # Check for summary.total_results first (SpiderFoot new format)
            if "summary" in data and isinstance(data["summary"], dict):
                total = data["summary"].get("total_results", data["summary"].get("total_findings"))
                if total is not None and total > 0:
                    return total

            # Check for results array (SpiderFoot wrapped format)
            if "results" in data and isinstance(data["results"], list):
                return len(data["results"])

            count = 0
            # Standard keys
            for key in ["emails", "hosts", "ips", "sites", "profiles", "results", "urls",
                       "subdomains", "contacts", "domains"]:
                if key in data and isinstance(data[key], list):
                    count += len(data[key])

            # Photon-specific keys
            for key in ["emails_found", "social_accounts", "javascript_files",
                       "api_endpoints", "secrets_found", "dns_data"]:
                if key in data and isinstance(data[key], list):
                    count += len(data[key])

            # h8mail-specific keys (breaches, leaked passwords, related emails)
            for key in ["breaches", "leaked_passwords", "related_emails", "sources_checked"]:
                if key in data and isinstance(data[key], list):
                    count += len(data[key])


            # Handle nested url structures (Photon: urls_found.internal/external)
            if "urls_found" in data and isinstance(data["urls_found"], dict):
                for url_type in ["internal", "external", "with_params"]:
                    if url_type in data["urls_found"] and isinstance(data["urls_found"][url_type], list):
                        count += len(data["urls_found"][url_type])

            # Handle nested files structures (Photon: files_found.documents/images)
            if "files_found" in data and isinstance(data["files_found"], dict):
                for file_type in ["documents", "images", "other"]:
                    if file_type in data["files_found"] and isinstance(data["files_found"][file_type], list):
                        count += len(data["files_found"][file_type])

            return count if count > 0 else 1

        return 0

    def _empty_results(self) -> Dict[str, Any]:
        """Return empty results structure."""
        return {
            "categories": {cat: [] for cat in self.CATEGORIES},
            "raw_tools": {},
            "total_findings": 0,
        }


# Global instance
result_aggregator = ResultAggregator()
