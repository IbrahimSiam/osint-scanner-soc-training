"""
OSINT Unified Scanner - Enums
Enumeration types for scan requests, statuses, and tools.
"""

from enum import Enum


class TargetType(str, Enum):
    """Type of target to scan"""
    EMAIL = "email"
    DOMAIN = "domain"
    USERNAME = "username"


class ToolName(str, Enum):
    """Available OSINT tools"""
    THEHARVESTER = "theharvester"
    SHERLOCK = "sherlock"
    HOLEHE = "holehe"
    SPIDERFOOT = "spiderfoot"
    SOCIAL_ANALYZER = "social_analyzer"
    RECON_NG = "recon_ng"
    PHOTON = "photon"
    AMASS = "amass"
    OSRFRAMEWORK = "osrframework"
    H8MAIL = "h8mail"        # Email breach hunting (no auth needed)


class ScanStatus(str, Enum):
    """Overall scan status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"  # Some tools failed
    FAILED = "failed"
    CANCELLED = "cancelled"


class ToolStatus(str, Enum):
    """Individual tool execution status"""
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


class ReportFormat(str, Enum):
    """Report export formats"""
    JSON = "json"
    HTML = "html"
    PDF = "pdf"
    CSV = "csv"


class AuditAction(str, Enum):
    """Audit log action types"""
    SCAN_STARTED = "scan_started"
    SCAN_COMPLETED = "scan_completed"
    SCAN_CANCELLED = "scan_cancelled"
    SCAN_DELETED = "scan_deleted"
    SCAN_FAILED = "scan_failed"
    TOOL_STARTED = "tool_started"
    TOOL_COMPLETED = "tool_completed"
    TOOL_FAILED = "tool_failed"
    REPORT_GENERATED = "report_generated"
    REPORT_DOWNLOADED = "report_downloaded"


# ===========================================
# Tool-Target Type Mapping
# ===========================================
# Defines which tools work with which target types

TOOL_TARGET_MAPPING: dict[TargetType, list[ToolName]] = {
    TargetType.EMAIL: [
        ToolName.SPIDERFOOT,    # Comprehensive OSINT (handles email) - any target
        ToolName.HOLEHE,        # Check if email registered on 120+ websites
        ToolName.H8MAIL,        # Email breach hunting (data leaks, passwords) - no auth needed
    ],
    TargetType.DOMAIN: [
        ToolName.THEHARVESTER,  # Find emails, subdomains, IPs from 16+ sources
        ToolName.SPIDERFOOT,    # Comprehensive OSINT
        ToolName.RECON_NG,      # Modular recon framework (15 modules)
        ToolName.PHOTON,        # Fast crawler for emails, URLs, subdomains
        ToolName.AMASS,         # Advanced subdomain enumeration with brute force
    ],
    TargetType.USERNAME: [
        ToolName.SHERLOCK,      # Find social media profiles (400+ sites)
        ToolName.SOCIAL_ANALYZER,  # Social media analysis
        ToolName.SPIDERFOOT,    # Comprehensive OSINT
    ],
}


def get_valid_tools(target_type: TargetType) -> list[ToolName]:
    """Get list of valid tools for a target type."""
    return TOOL_TARGET_MAPPING.get(target_type, [])


def is_tool_valid_for_target(tool: ToolName, target_type: TargetType) -> bool:
    """Check if a tool is valid for a specific target type."""
    return tool in TOOL_TARGET_MAPPING.get(target_type, [])
