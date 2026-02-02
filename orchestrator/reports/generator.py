"""
OSINT Unified Scanner - Report Generator
Generate reports in JSON, HTML, PDF, and CSV formats.
"""

import csv
import json
from datetime import datetime
from io import StringIO
from pathlib import Path
from typing import Optional
from uuid import UUID

from jinja2 import Environment, FileSystemLoader
from loguru import logger

from config.settings import settings
from models.enums import ReportFormat
from services.job_manager import job_manager
from services.result_aggregator import result_aggregator


class ReportGenerator:
    """
    Generates scan reports in multiple formats:
    - JSON: Raw data export
    - HTML: Styled report for web viewing
    - PDF: Print-ready report (via WeasyPrint)
    - CSV: Spreadsheet-compatible export
    """

    def __init__(self):
        # Set up Jinja2 template environment
        template_dir = Path(__file__).parent / "templates"
        self.jinja_env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=True,
        )

    def generate_report(
        self,
        scan_id: UUID,
        format: ReportFormat,
    ) -> Optional[str]:
        """
        Generate a report for the given scan.

        Args:
            scan_id: UUID of the scan
            format: Output format (json, html, pdf, csv)

        Returns:
            Path to generated report file, or None on error
        """
        # Get scan data
        scan = job_manager.get_scan(scan_id)
        if not scan:
            logger.error(f"Scan {scan_id} not found")
            return None

        # Get aggregated results
        results = result_aggregator.get_aggregated_results(scan_id)

        # Prepare report directory
        reports_dir = Path(settings.reports_dir) / str(scan_id)
        reports_dir.mkdir(parents=True, exist_ok=True)

        # Generate based on format
        try:
            if format == ReportFormat.JSON:
                return self._generate_json(scan_id, scan, results, reports_dir)
            elif format == ReportFormat.HTML:
                return self._generate_html(scan_id, scan, results, reports_dir)
            elif format == ReportFormat.PDF:
                return self._generate_pdf(scan_id, scan, results, reports_dir)
            elif format == ReportFormat.CSV:
                return self._generate_csv(scan_id, scan, results, reports_dir)
            else:
                logger.error(f"Unknown report format: {format}")
                return None
        except Exception as e:
            logger.exception(f"Failed to generate {format.value} report: {e}")
            return None

    def _generate_json(
        self,
        scan_id: UUID,
        scan,
        results: dict,
        reports_dir: Path,
    ) -> str:
        """Generate JSON report."""
        output_path = reports_dir / "report.json"

        report_data = {
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "training_notice": "FOR SOC TEAM TRAINING PURPOSES ONLY",
            "scan": {
                "scan_id": str(scan.scan_id),
                "target": scan.target,
                "target_type": scan.target_type.value,
                "status": scan.status.value,
                "created_at": scan.created_at.isoformat() if scan.created_at else None,
                "completed_at": scan.completed_at.isoformat() if scan.completed_at else None,
                "tools": [
                    {
                        "tool": t.tool.value,
                        "status": t.status.value,
                        "result_count": t.result_count,
                        "duration_seconds": t.duration_seconds,
                        "error_message": t.error_message,
                    }
                    for t in scan.tools
                ],
            },
            "results": results,
        }

        with open(output_path, "w") as f:
            json.dump(report_data, f, indent=2)

        logger.info(f"Generated JSON report: {output_path}")
        return str(output_path)

    def _generate_html(
        self,
        scan_id: UUID,
        scan,
        results: dict,
        reports_dir: Path,
    ) -> str:
        """Generate HTML report."""
        output_path = reports_dir / "report.html"

        # Prepare template context
        context = {
            "scan": {
                "scan_id": str(scan.scan_id),
                "target": scan.target,
                "target_type": scan.target_type.value,
                "status": scan.status.value,
                "created_at": scan.created_at.strftime("%Y-%m-%d %H:%M:%S UTC") if scan.created_at else None,
                "completed_at": scan.completed_at.strftime("%Y-%m-%d %H:%M:%S UTC") if scan.completed_at else None,
                "tools": [
                    {
                        "tool": t.tool.value,
                        "status": t.status.value,
                        "result_count": t.result_count,
                        "duration_seconds": t.duration_seconds,
                        "error_message": t.error_message,
                    }
                    for t in scan.tools
                ],
            },
            "results": results,
            "generated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
        }

        # Render template
        template = self.jinja_env.get_template("report.html")
        html_content = template.render(**context)

        with open(output_path, "w") as f:
            f.write(html_content)

        logger.info(f"Generated HTML report: {output_path}")
        return str(output_path)

    def _generate_pdf(
        self,
        scan_id: UUID,
        scan,
        results: dict,
        reports_dir: Path,
    ) -> str:
        """Generate PDF report using WeasyPrint."""
        output_path = reports_dir / "report.pdf"

        # First generate HTML
        html_path = self._generate_html(scan_id, scan, results, reports_dir)

        try:
            from weasyprint import HTML, CSS

            # Read the HTML content
            with open(html_path, "r") as f:
                html_content = f.read()

            # Read CSS separately for better control
            css_path = Path(__file__).parent / "templates" / "styles.css"
            css_content = ""
            if css_path.exists():
                with open(css_path, "r") as f:
                    css_content = f.read()

            # Generate PDF
            html = HTML(string=html_content, base_url=str(reports_dir))

            if css_content:
                css = CSS(string=css_content)
                html.write_pdf(str(output_path), stylesheets=[css])
            else:
                html.write_pdf(str(output_path))

            logger.info(f"Generated PDF report: {output_path}")
            return str(output_path)

        except ImportError:
            logger.warning("WeasyPrint not installed, falling back to HTML")
            return html_path
        except Exception as e:
            logger.error(f"PDF generation failed: {e}, falling back to HTML")
            return html_path

    def _generate_csv(
        self,
        scan_id: UUID,
        scan,
        results: dict,
        reports_dir: Path,
    ) -> str:
        """Generate CSV report with all findings."""
        output_path = reports_dir / "report.csv"

        # Flatten all results into rows
        rows = []

        for category, items in results.get("categories", {}).items():
            for item in items:
                row = {
                    "category": category,
                    "value": item.get("value", ""),
                    "source": item.get("source", ""),
                    "type": item.get("type", ""),
                }
                # Add additional fields
                for key, value in item.items():
                    if key not in ["value", "source", "type"]:
                        row[key] = str(value) if value else ""
                rows.append(row)

        # Determine all columns
        if rows:
            all_columns = set()
            for row in rows:
                all_columns.update(row.keys())
            # Ensure standard columns come first
            columns = ["category", "value", "source", "type"]
            columns.extend(sorted(col for col in all_columns if col not in columns))
        else:
            columns = ["category", "value", "source", "type"]

        # Write CSV
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

        logger.info(f"Generated CSV report: {output_path}")
        return str(output_path)

    def get_report_path(self, scan_id: UUID, format: ReportFormat) -> Optional[str]:
        """Get path to existing report if it exists."""
        reports_dir = Path(settings.reports_dir) / str(scan_id)

        extension_map = {
            ReportFormat.JSON: "report.json",
            ReportFormat.HTML: "report.html",
            ReportFormat.PDF: "report.pdf",
            ReportFormat.CSV: "report.csv",
        }

        filename = extension_map.get(format)
        if not filename:
            return None

        path = reports_dir / filename
        return str(path) if path.exists() else None

    def get_available_formats(self, scan_id: UUID) -> list:
        """Get list of available report formats for a scan."""
        reports_dir = Path(settings.reports_dir) / str(scan_id)

        if not reports_dir.exists():
            return []

        available = []
        for format in ReportFormat:
            path = self.get_report_path(scan_id, format)
            if path:
                available.append(format.value)

        return available


# Global instance
report_generator = ReportGenerator()
