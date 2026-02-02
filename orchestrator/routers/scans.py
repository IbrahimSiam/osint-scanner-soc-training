"""
OSINT Unified Scanner - Scans Router
API endpoints for scan management.
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, status

from models.enums import ScanStatus, TargetType, ToolName, get_valid_tools, TOOL_TARGET_MAPPING
from models.schemas import ScanRequest, ScanResponse
from services.job_manager import job_manager
from utils.validators import validate_target

router = APIRouter(prefix="/api", tags=["Scans"])


@router.get("/tools")
async def get_all_tools() -> dict:
    """
    Get all tools and their supported target types.

    Returns mapping of target_type -> valid_tools for frontend UI.
    """
    return {
        "tool_mapping": {
            target_type.value: [tool.value for tool in tools]
            for target_type, tools in TOOL_TARGET_MAPPING.items()
        },
        "descriptions": {
            "email": {
                "holehe": "Check if email is registered on 120+ websites",
                "spiderfoot": "Comprehensive OSINT scanning (emails, domains, IPs)",
            },
            "domain": {
                "theharvester": "Find subdomains, emails, IPs from public sources",
                "spiderfoot": "Comprehensive OSINT scanning (emails, domains, IPs)",
            },
            "username": {
                "sherlock": "Search 300+ social media sites for username",
                "social_analyzer": "Analyze social media profiles",
                "spiderfoot": "Comprehensive OSINT scanning (emails, domains, IPs)",
            },
        }
    }


@router.get("/tools/{target_type}")
async def get_valid_tools_for_type(target_type: TargetType) -> dict:
    """
    Get valid tools for a specific target type.

    - **target_type**: email, domain, or username
    """
    valid = get_valid_tools(target_type)
    return {
        "target_type": target_type.value,
        "valid_tools": [t.value for t in valid],
    }


@router.post("/scan", response_model=ScanResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_scan(request: ScanRequest, req: Request) -> ScanResponse:
    """
    Start a new OSINT scan.

    - **target**: Email, domain, or username to scan
    - **target_type**: Type of target (email, domain, username)
    - **tools**: List of tools to use (1-5)
    - **options**: Optional tool-specific configuration
    """
    # Validate target
    is_valid, result = validate_target(request.target, request.target_type)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "invalid_target", "message": result}
        )

    # Update target with sanitized value
    request.target = result

    # Get client info for audit
    ip_address = req.client.host if req.client else None
    user_agent = req.headers.get("user-agent")

    try:
        scan = await job_manager.create_scan(
            request=request,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return scan
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"error": "rate_limit", "message": str(e)}
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "scan_failed", "message": str(e)}
        )


@router.get("/scan/{scan_id}", response_model=ScanResponse)
async def get_scan_status(scan_id: UUID) -> ScanResponse:
    """
    Get the status of a scan by ID.
    """
    scan = job_manager.get_scan(scan_id)
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "scan_not_found", "message": f"Scan {scan_id} not found"}
        )
    return scan


@router.delete("/scan/{scan_id}", response_model=ScanResponse)
async def cancel_scan(scan_id: UUID) -> ScanResponse:
    """
    Cancel a running scan.
    """
    scan = job_manager.get_scan(scan_id)
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "scan_not_found", "message": f"Scan {scan_id} not found"}
        )

    if scan.status not in [ScanStatus.PENDING, ScanStatus.RUNNING]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": "scan_not_running", "message": f"Scan is already {scan.status.value}"}
        )

    cancelled = await job_manager.cancel_scan(scan_id)
    if not cancelled:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "cancel_failed", "message": "Failed to cancel scan"}
        )

    return cancelled


@router.get("/scans")
async def list_scans(
    status: Optional[ScanStatus] = None,
    limit: int = 20,
) -> dict:
    """
    List recent scans with optional status filter.

    - **status**: Filter by scan status (optional)
    - **limit**: Maximum number of scans to return (default: 20, max: 100)
    """
    limit = min(max(1, limit), 100)
    scans = job_manager.list_scans(status=status, limit=limit)

    return {
        "scans": scans,
        "total": len(scans),
    }


@router.post("/scan/{scan_id}/retry", response_model=ScanResponse, status_code=status.HTTP_202_ACCEPTED)
async def retry_scan(scan_id: UUID, req: Request) -> ScanResponse:
    """
    Retry a failed or cancelled scan with the same parameters.
    """
    old_scan = job_manager.get_scan(scan_id)
    if not old_scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "scan_not_found", "message": f"Scan {scan_id} not found"}
        )

    if old_scan.status not in [ScanStatus.FAILED, ScanStatus.CANCELLED, ScanStatus.PARTIAL]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": "scan_not_retryable", "message": f"Scan status is {old_scan.status.value}, only failed/cancelled/partial scans can be retried"}
        )

    # Create a new scan request from the old one
    from models.schemas import ScanRequest
    from models.enums import ToolName

    new_request = ScanRequest(
        target=old_scan.target,
        target_type=old_scan.target_type,
        tools=[ToolName(t.tool) for t in old_scan.tools],
    )

    # Get client info for audit
    ip_address = req.client.host if req.client else None
    user_agent = req.headers.get("user-agent")

    try:
        scan = await job_manager.create_scan(
            request=new_request,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return scan
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"error": "rate_limit", "message": str(e)}
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "scan_failed", "message": str(e)}
        )


@router.get("/scan/{scan_id}/logs")
async def get_scan_logs(scan_id: UUID) -> dict:
    """
    Get logs for a scan (tool output and any container logs saved).
    """
    scan = job_manager.get_scan(scan_id)
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "scan_not_found", "message": f"Scan {scan_id} not found"}
        )

    logs = job_manager.get_scan_logs(scan_id)
    return {
        "scan_id": str(scan_id),
        "logs": logs,
    }


@router.delete("/scan/{scan_id}/delete", status_code=status.HTTP_200_OK)
async def delete_scan(scan_id: UUID) -> dict:
    """
    Permanently delete a scan and all its data.
    Only completed, failed, cancelled, or partial scans can be deleted.
    Running/pending scans must be cancelled first.
    """
    scan = job_manager.get_scan(scan_id)
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "scan_not_found", "message": f"Scan {scan_id} not found"}
        )

    if scan.status in [ScanStatus.PENDING, ScanStatus.RUNNING]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": "scan_running", "message": "Cannot delete running scan. Cancel it first."}
        )

    deleted = await job_manager.delete_scan(scan_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "delete_failed", "message": "Failed to delete scan"}
        )

    return {
        "success": True,
        "message": f"Scan {scan_id} deleted successfully",
        "scan_id": str(scan_id),
    }


@router.delete("/scans/history", status_code=status.HTTP_200_OK)
async def clear_scan_history() -> dict:
    """
    Delete all completed/failed/cancelled scans.
    Running and pending scans are preserved.
    """
    deleted_count = await job_manager.delete_all_scans()

    return {
        "success": True,
        "message": f"Deleted {deleted_count} scans",
        "deleted_count": deleted_count,
    }
