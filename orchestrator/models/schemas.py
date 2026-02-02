"""
OSINT Unified Scanner - Pydantic Schemas
Request/Response models for API validation.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from pydantic import model_validator

from .enums import (
    TargetType,
    ToolName,
    ScanStatus,
    ToolStatus,
    ReportFormat,
    AuditAction,
    get_valid_tools,
    is_tool_valid_for_target,
)


# ===========================================
# Scan Request/Response
# ===========================================

class ScanRequest(BaseModel):
    """Request to start a new OSINT scan"""
    target: str = Field(..., min_length=3, max_length=255, description="Target to scan")
    target_type: TargetType = Field(..., description="Type of target")
    tools: list[ToolName] = Field(..., min_length=1, max_length=5, description="Tools to use")
    options: Optional[dict] = Field(default_factory=dict, description="Tool-specific options")

    @model_validator(mode='after')
    def validate_tools_for_target_type(self):
        """Validate that selected tools are appropriate for the target type."""
        invalid_tools = []
        for tool in self.tools:
            if not is_tool_valid_for_target(tool, self.target_type):
                invalid_tools.append(tool.value)

        if invalid_tools:
            valid_tools = [t.value for t in get_valid_tools(self.target_type)]
            raise ValueError(
                f"Invalid tools for {self.target_type.value}: {invalid_tools}. "
                f"Valid tools are: {valid_tools}"
            )
        return self

    model_config = {
        "json_schema_extra": {
            "example": {
                "target": "john.doe@example.com",
                "target_type": "email",
                "tools": ["holehe", "spiderfoot"],
                "options": {}
            }
        }
    }


class ToolProgress(BaseModel):
    """Progress for individual tool"""
    tool: ToolName
    status: ToolStatus
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[int] = None
    result_count: Optional[int] = None
    error_message: Optional[str] = None


class ScanResponse(BaseModel):
    """Scan status response"""
    scan_id: UUID
    target: str
    target_type: TargetType
    status: ScanStatus
    tools: list[ToolProgress]
    created_at: datetime
    completed_at: Optional[datetime] = None
    total_findings: Optional[int] = None


# ===========================================
# Result Models
# ===========================================

class EmailFinding(BaseModel):
    """Email address found"""
    value: str
    source: ToolName
    verified: bool = False


class SocialProfile(BaseModel):
    """Social media profile found"""
    platform: str
    url: str
    username: Optional[str] = None
    exists: bool = True
    source: ToolName


class RegisteredSite(BaseModel):
    """Site where email is registered"""
    site: str
    exists: bool
    email_recovery: Optional[str] = None
    phone_recovery: Optional[str] = None
    source: ToolName


class SubdomainFinding(BaseModel):
    """Subdomain discovered"""
    subdomain: str
    ip_address: Optional[str] = None
    source: ToolName


class IPFinding(BaseModel):
    """IP address discovered"""
    ip: str
    services: list[str] = Field(default_factory=list)
    ports: list[int] = Field(default_factory=list)
    source: ToolName


class AggregatedResults(BaseModel):
    """Combined results from all tools"""
    scan_id: UUID
    target: str
    target_type: TargetType
    summary: dict = Field(default_factory=lambda: {
        "emails_found": 0,
        "social_profiles_found": 0,
        "registered_sites": 0,
        "subdomains_found": 0,
        "ip_addresses_found": 0
    })
    categories: dict = Field(default_factory=lambda: {
        "emails": [],
        "social_profiles": [],
        "registered_sites": [],
        "subdomains": [],
        "ip_addresses": []
    })
    raw_results: dict = Field(default_factory=dict)


# ===========================================
# Report Models
# ===========================================

class ReportRequest(BaseModel):
    """Request to generate a report"""
    format: ReportFormat
    include_raw: bool = False
    sections: list[str] = Field(
        default=["summary", "emails", "profiles", "domains"],
        description="Sections to include in report"
    )


class ReportResponse(BaseModel):
    """Report generation response"""
    scan_id: UUID
    format: ReportFormat
    filename: str
    download_url: str
    generated_at: datetime
    size_bytes: int


# ===========================================
# Audit Models
# ===========================================

class AuditEntry(BaseModel):
    """Audit log entry for compliance tracking"""
    timestamp: datetime
    action: AuditAction
    user: Optional[str] = "anonymous"
    scan_id: Optional[UUID] = None
    target: Optional[str] = None
    target_type: Optional[TargetType] = None
    tools: Optional[list[ToolName]] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    details: Optional[dict] = None
