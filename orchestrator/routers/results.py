"""
OSINT Unified Scanner - Results Router
API endpoints for accessing scan results.
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from models.enums import ToolName
from services.job_manager import job_manager
from services.result_aggregator import result_aggregator

router = APIRouter(prefix="/api", tags=["Results"])


@router.get("/scan/{scan_id}/results")
async def get_scan_results(
    scan_id: UUID,
    category: Optional[str] = None,
) -> dict:
    """
    Get aggregated results for a completed scan.

    - **scan_id**: UUID of the scan
    - **category**: Optional filter by category (emails, profiles, domains, hosts, ips, urls, usernames, other)

    Returns:
    - categories: Results organized by category
    - raw_tools: Summary of each tool's results
    - total_findings: Total count of unique findings
    """
    # Check scan exists
    scan = job_manager.get_scan(scan_id)
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "scan_not_found", "message": f"Scan {scan_id} not found"}
        )

    # Get aggregated results
    results = result_aggregator.get_aggregated_results(scan_id)

    # Filter by category if specified
    if category:
        if category not in result_aggregator.CATEGORIES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": "invalid_category",
                    "message": f"Invalid category. Must be one of: {', '.join(result_aggregator.CATEGORIES)}"
                }
            )
        results["categories"] = {category: results["categories"].get(category, [])}

    # Add scan metadata
    results["scan"] = {
        "scan_id": str(scan.scan_id),
        "target": scan.target,
        "target_type": scan.target_type.value,
        "status": scan.status.value,
        "created_at": scan.created_at.isoformat() if scan.created_at else None,
        "completed_at": scan.completed_at.isoformat() if scan.completed_at else None,
    }

    return results


@router.get("/scan/{scan_id}/results/{tool}")
async def get_tool_results(scan_id: UUID, tool: str) -> dict:
    """
    Get raw results for a specific tool.

    - **scan_id**: UUID of the scan
    - **tool**: Tool name (theharvester, sherlock, holehe, spiderfoot, social_analyzer)

    Returns the raw tool output as JSON.
    """
    # Validate tool name
    valid_tools = [t.value for t in ToolName]
    if tool not in valid_tools:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "invalid_tool",
                "message": f"Invalid tool. Must be one of: {', '.join(valid_tools)}"
            }
        )

    # Check scan exists
    scan = job_manager.get_scan(scan_id)
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "scan_not_found", "message": f"Scan {scan_id} not found"}
        )

    # Get tool results
    results = result_aggregator.get_tool_results(scan_id, tool)

    if results is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "results_not_found", "message": f"No results found for {tool}"}
        )

    return {
        "scan_id": str(scan_id),
        "tool": tool,
        "results": results,
    }


@router.get("/scan/{scan_id}/results/categories")
async def list_categories(scan_id: UUID) -> dict:
    """
    List available result categories and counts for a scan.

    Returns summary of findings per category.
    """
    # Check scan exists
    scan = job_manager.get_scan(scan_id)
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "scan_not_found", "message": f"Scan {scan_id} not found"}
        )

    results = result_aggregator.get_aggregated_results(scan_id)

    category_counts = {
        cat: len(items)
        for cat, items in results["categories"].items()
    }

    return {
        "scan_id": str(scan_id),
        "categories": category_counts,
        "total_findings": results["total_findings"],
        "available_categories": [
            cat for cat, count in category_counts.items() if count > 0
        ],
    }
