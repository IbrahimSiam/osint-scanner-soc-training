"""
OSINT Unified Scanner - Reports Router
API endpoints for report generation and download.
"""

from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from models.enums import ReportFormat
from services.job_manager import job_manager
from reports.generator import report_generator
from utils.audit import log_audit

router = APIRouter(prefix="/api", tags=["Reports"])


class GenerateReportRequest(BaseModel):
    """Request body for report generation."""
    format: ReportFormat


class GenerateReportResponse(BaseModel):
    """Response for report generation."""
    scan_id: str
    format: str
    download_url: str
    generated: bool


@router.post("/report/{scan_id}", response_model=GenerateReportResponse)
async def generate_report(scan_id: UUID, request: GenerateReportRequest) -> GenerateReportResponse:
    """
    Generate a report for a scan.

    - **scan_id**: UUID of the scan
    - **format**: Report format (json, html, pdf, csv)

    Returns the download URL for the generated report.
    """
    # Check scan exists
    scan = job_manager.get_scan(scan_id)
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "scan_not_found", "message": f"Scan {scan_id} not found"}
        )

    # Generate report
    report_path = report_generator.generate_report(scan_id, request.format)

    if not report_path:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "generation_failed", "message": "Failed to generate report"}
        )

    # Log audit
    log_audit(
        action="report_generated",
        scan_id=scan_id,
        target=scan.target,
        details={"format": request.format.value},
    )

    return GenerateReportResponse(
        scan_id=str(scan_id),
        format=request.format.value,
        download_url=f"/api/report/{scan_id}/{request.format.value}",
        generated=True,
    )


@router.get("/report/{scan_id}/{format}")
async def download_report(scan_id: UUID, format: str):
    """
    Download a generated report.

    - **scan_id**: UUID of the scan
    - **format**: Report format (json, html, pdf, csv)

    Returns the report file for download.
    """
    # Validate format
    try:
        report_format = ReportFormat(format)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "invalid_format",
                "message": f"Invalid format. Must be one of: json, html, pdf, csv"
            }
        )

    # Check scan exists
    scan = job_manager.get_scan(scan_id)
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "scan_not_found", "message": f"Scan {scan_id} not found"}
        )

    # Get report path
    report_path = report_generator.get_report_path(scan_id, report_format)

    # If report doesn't exist, generate it
    if not report_path:
        report_path = report_generator.generate_report(scan_id, report_format)

    if not report_path or not Path(report_path).exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "report_not_found", "message": "Report not found"}
        )

    # Determine content type and filename
    content_types = {
        ReportFormat.JSON: "application/json",
        ReportFormat.HTML: "text/html",
        ReportFormat.PDF: "application/pdf",
        ReportFormat.CSV: "text/csv",
    }

    content_type = content_types.get(report_format, "application/octet-stream")
    filename = f"osint_report_{scan.target}_{scan_id}.{format}"

    # Sanitize filename
    filename = "".join(c for c in filename if c.isalnum() or c in "._-")

    # Log audit
    log_audit(
        action="report_downloaded",
        scan_id=scan_id,
        target=scan.target,
        details={"format": format},
    )

    return FileResponse(
        path=report_path,
        media_type=content_type,
        filename=filename,
    )


@router.get("/report/{scan_id}/formats")
async def list_available_formats(scan_id: UUID) -> dict:
    """
    List available report formats for a scan.

    Returns which formats have already been generated and can be downloaded.
    """
    # Check scan exists
    scan = job_manager.get_scan(scan_id)
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "scan_not_found", "message": f"Scan {scan_id} not found"}
        )

    available = report_generator.get_available_formats(scan_id)

    return {
        "scan_id": str(scan_id),
        "available_formats": available,
        "all_formats": [f.value for f in ReportFormat],
    }
