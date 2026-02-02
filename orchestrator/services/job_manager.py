"""
OSINT Unified Scanner - Job Manager
Manages scan jobs, tool execution, and result aggregation.
"""

import asyncio
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from uuid import UUID, uuid4

from loguru import logger

from config.settings import settings
from models.enums import TargetType, ToolName, ScanStatus, ToolStatus, AuditAction
from models.schemas import ScanRequest, ScanResponse, ToolProgress
from services.tool_runner import tool_runner
from services.websocket_manager import websocket_manager
from utils.audit import log_audit


class JobManager:
    """
    Manages OSINT scan jobs including:
    - Job creation and tracking
    - Parallel tool execution
    - Progress reporting via WebSocket
    - Result persistence
    """

    def __init__(self):
        # In-memory job tracking (could be Redis for multi-instance)
        self.active_scans: Dict[UUID, ScanResponse] = {}
        self.running_tasks: Dict[UUID, List[asyncio.Task]] = {}

    async def create_scan(
        self,
        request: ScanRequest,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> ScanResponse:
        """
        Create a new scan job and start execution.
        """
        scan_id = uuid4()
        now = datetime.utcnow()

        # Check concurrent scan limit
        running_count = len([s for s in self.active_scans.values()
                            if s.status == ScanStatus.RUNNING])
        if running_count >= settings.max_concurrent_scans:
            raise ValueError(f"Maximum concurrent scans ({settings.max_concurrent_scans}) reached")

        # Initialize tool progress
        tools_progress = [
            ToolProgress(
                tool=tool,
                status=ToolStatus.QUEUED,
            )
            for tool in request.tools
        ]

        # Create scan response
        scan = ScanResponse(
            scan_id=scan_id,
            target=request.target,
            target_type=request.target_type,
            status=ScanStatus.PENDING,
            tools=tools_progress,
            created_at=now,
        )

        # Store in memory
        self.active_scans[scan_id] = scan

        # Create results directory
        results_dir = Path(settings.results_dir) / str(scan_id)
        results_dir.mkdir(parents=True, exist_ok=True)

        # Save metadata
        await self._save_metadata(scan)

        # Log audit
        log_audit(
            action=AuditAction.SCAN_STARTED,
            scan_id=scan_id,
            target=request.target,
            target_type=request.target_type,
            tools=request.tools,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        # Start execution in background
        asyncio.create_task(self._execute_scan(scan_id, request))

        logger.info(f"Created scan {scan_id} for target {request.target}")
        return scan

    async def _execute_scan(self, scan_id: UUID, request: ScanRequest) -> None:
        """
        Execute all tools for a scan in parallel.
        """
        scan = self.active_scans.get(scan_id)
        if not scan:
            return

        # Update status to running
        scan.status = ScanStatus.RUNNING
        await self._save_metadata(scan)

        # Create tasks for each tool
        tasks = []
        for i, tool in enumerate(request.tools):
            task = asyncio.create_task(
                self._run_tool(scan_id, tool, request.target, request.target_type, request.options, i)
            )
            tasks.append(task)

        self.running_tasks[scan_id] = tasks

        # Wait for all tools to complete
        try:
            await asyncio.gather(*tasks, return_exceptions=True)
        except Exception as e:
            logger.error(f"Error in scan execution: {e}")

        # Finalize scan
        await self._finalize_scan(scan_id)

    async def _run_tool(
        self,
        scan_id: UUID,
        tool: ToolName,
        target: str,
        target_type: "TargetType",
        options: Optional[dict],
        index: int,
    ) -> None:
        """
        Run a single tool and update progress.
        """
        scan = self.active_scans.get(scan_id)
        if not scan:
            return

        # Update status to running
        scan.tools[index].status = ToolStatus.RUNNING
        scan.tools[index].started_at = datetime.utcnow()
        await self._save_metadata(scan)

        # Broadcast start
        await websocket_manager.broadcast_tool_started(scan_id, tool.value)

        # Run the tool
        result = await tool_runner.run_tool(
            tool=tool,
            target=target,
            target_type=target_type,
            scan_id=scan_id,
            options=options,
        )

        # Update progress
        scan.tools[index].status = result["status"]
        scan.tools[index].completed_at = datetime.utcnow()
        scan.tools[index].duration_seconds = result["duration_seconds"]
        scan.tools[index].result_count = result["result_count"]
        scan.tools[index].error_message = result.get("error_message")

        await self._save_metadata(scan)

        # Broadcast completion
        await websocket_manager.broadcast_tool_completed(
            scan_id=scan_id,
            tool=tool.value,
            status=result["status"].value,
            result_count=result["result_count"],
            duration_seconds=result["duration_seconds"],
            error_message=result.get("error_message"),
        )

        logger.info(f"Tool {tool.value} completed for scan {scan_id}: {result['status'].value}")

    async def _finalize_scan(self, scan_id: UUID) -> None:
        """
        Finalize scan after all tools complete.
        """
        scan = self.active_scans.get(scan_id)
        if not scan:
            return

        # Calculate final status
        completed_count = sum(1 for t in scan.tools if t.status == ToolStatus.COMPLETED)
        failed_count = sum(1 for t in scan.tools if t.status in [ToolStatus.FAILED, ToolStatus.TIMEOUT])
        total = len(scan.tools)

        if completed_count == total:
            scan.status = ScanStatus.COMPLETED
        elif completed_count > 0:
            scan.status = ScanStatus.PARTIAL
        else:
            scan.status = ScanStatus.FAILED

        scan.completed_at = datetime.utcnow()

        # Calculate total findings
        scan.total_findings = sum(t.result_count or 0 for t in scan.tools)

        await self._save_metadata(scan)

        # Calculate duration
        duration = int((scan.completed_at - scan.created_at).total_seconds())

        # Broadcast completion
        await websocket_manager.broadcast_scan_completed(
            scan_id=scan_id,
            status=scan.status.value,
            total_findings=scan.total_findings,
            tools_completed=completed_count,
            tools_failed=failed_count,
            duration_seconds=duration,
        )

        # Log audit
        log_audit(
            action=AuditAction.SCAN_COMPLETED,
            scan_id=scan_id,
            target=scan.target,
            target_type=scan.target_type,
            details={
                "status": scan.status.value,
                "total_findings": scan.total_findings,
                "duration_seconds": duration,
            },
        )

        # Clean up
        if scan_id in self.running_tasks:
            del self.running_tasks[scan_id]

        logger.info(f"Scan {scan_id} finalized: {scan.status.value} with {scan.total_findings} findings")

    async def cancel_scan(self, scan_id: UUID) -> Optional[ScanResponse]:
        """
        Cancel a running scan.
        Works for both in-memory scans and orphaned scans loaded from disk.
        """
        # Try in-memory first
        scan = self.active_scans.get(scan_id)

        # If not in memory, try loading from disk
        if not scan:
            scan = self._load_metadata(scan_id)

        if not scan:
            return None

        if scan.status not in [ScanStatus.RUNNING, ScanStatus.PENDING]:
            return scan

        # Cancel running tasks (if any in memory)
        tasks = self.running_tasks.get(scan_id, [])
        for task in tasks:
            task.cancel()

        # Also kill any Docker containers for this scan
        await self._kill_scan_containers(scan_id)

        # Update status
        scan.status = ScanStatus.CANCELLED
        scan.completed_at = datetime.utcnow()

        # Update in memory if present
        if scan_id in self.active_scans:
            self.active_scans[scan_id] = scan

        await self._save_metadata(scan)

        # Log audit
        log_audit(
            action=AuditAction.SCAN_CANCELLED,
            scan_id=scan_id,
            target=scan.target,
        )

        logger.info(f"Scan {scan_id} cancelled")
        return scan

    async def delete_scan(self, scan_id: UUID) -> bool:
        """
        Permanently delete a scan and all its data.
        Only completed, failed, cancelled, or partial scans can be deleted.
        Returns True if deleted successfully.
        """
        scan = self.get_scan(scan_id)
        if not scan:
            return False

        # Cannot delete running or pending scans - must cancel first
        if scan.status in [ScanStatus.RUNNING, ScanStatus.PENDING]:
            return False

        # Remove from memory if present
        if scan_id in self.active_scans:
            del self.active_scans[scan_id]

        # Delete results directory
        results_dir = Path(settings.results_dir) / str(scan_id)
        if results_dir.exists():
            try:
                shutil.rmtree(results_dir)
                logger.info(f"Deleted results directory for scan {scan_id}")
            except Exception as e:
                logger.error(f"Failed to delete results directory: {e}")
                return False

        # Delete reports directory
        reports_dir = Path(settings.reports_dir) / str(scan_id)
        if reports_dir.exists():
            try:
                shutil.rmtree(reports_dir)
                logger.info(f"Deleted reports directory for scan {scan_id}")
            except Exception as e:
                logger.warning(f"Failed to delete reports directory: {e}")

        # Log audit
        log_audit(
            action=AuditAction.SCAN_DELETED,
            scan_id=scan_id,
            target=scan.target,
            target_type=scan.target_type,
        )

        logger.info(f"Scan {scan_id} permanently deleted")
        return True

    async def delete_all_scans(self) -> int:
        """
        Delete all completed/failed/cancelled scans.
        Returns count of deleted scans.
        """
        deleted_count = 0

        # Get all scans from disk
        results_path = Path(settings.results_dir)
        if not results_path.exists():
            return 0

        for scan_dir in list(results_path.iterdir()):
            if scan_dir.is_dir():
                try:
                    scan_id = UUID(scan_dir.name)
                    scan = self.get_scan(scan_id)

                    # Only delete non-running scans
                    if scan and scan.status not in [ScanStatus.RUNNING, ScanStatus.PENDING]:
                        if await self.delete_scan(scan_id):
                            deleted_count += 1
                    elif not scan:
                        # Orphaned directory without metadata - delete it
                        shutil.rmtree(scan_dir)
                        deleted_count += 1
                except ValueError:
                    # Invalid UUID directory name - skip
                    continue
                except Exception as e:
                    logger.warning(f"Failed to delete scan directory {scan_dir}: {e}")

        logger.info(f"Deleted {deleted_count} scans")
        return deleted_count

    async def _kill_scan_containers(self, scan_id: UUID) -> None:
        """Kill any running Docker containers for this scan."""
        try:
            import docker
            client = docker.from_env()

            # Find and kill containers with scan_id in their command/env
            for container in client.containers.list():
                try:
                    # Check if container is for this scan by checking mounted volumes
                    mounts = container.attrs.get('Mounts', [])
                    for mount in mounts:
                        if str(scan_id) in mount.get('Source', ''):
                            logger.info(f"Killing container {container.name} for scan {scan_id}")
                            container.kill()
                            container.remove(force=True)
                            break
                except Exception as e:
                    logger.warning(f"Failed to kill container {container.name}: {e}")
        except Exception as e:
            logger.warning(f"Failed to kill scan containers: {e}")

    def get_scan(self, scan_id: UUID) -> Optional[ScanResponse]:
        """
        Get scan status by ID.
        """
        # Check memory first
        if scan_id in self.active_scans:
            return self.active_scans[scan_id]

        # Try to load from disk
        return self._load_metadata(scan_id)

    def list_scans(
        self,
        status: Optional[ScanStatus] = None,
        limit: int = 20,
    ) -> List[ScanResponse]:
        """
        List recent scans with optional status filter.
        """
        # Get all scans from memory and disk
        scans = list(self.active_scans.values())

        # Also load recent from disk
        results_path = Path(settings.results_dir)
        if results_path.exists():
            for scan_dir in sorted(results_path.iterdir(), reverse=True)[:limit * 2]:
                if scan_dir.is_dir():
                    try:
                        scan_id = UUID(scan_dir.name)
                        if scan_id not in self.active_scans:
                            loaded = self._load_metadata(scan_id)
                            if loaded:
                                scans.append(loaded)
                    except ValueError:
                        continue

        # Filter by status
        if status:
            scans = [s for s in scans if s.status == status]

        # Sort by created_at descending
        scans.sort(key=lambda s: s.created_at, reverse=True)

        return scans[:limit]

    async def _save_metadata(self, scan: ScanResponse) -> None:
        """Save scan metadata to disk."""
        try:
            results_dir = Path(settings.results_dir) / str(scan.scan_id)
            results_dir.mkdir(parents=True, exist_ok=True)

            metadata_path = results_dir / "metadata.json"
            with open(metadata_path, "w") as f:
                json.dump(scan.model_dump(mode="json"), f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save metadata: {e}")

    def _load_metadata(self, scan_id: UUID) -> Optional[ScanResponse]:
        """Load scan metadata from disk."""
        try:
            metadata_path = Path(settings.results_dir) / str(scan_id) / "metadata.json"
            if not metadata_path.exists():
                return None

            with open(metadata_path, "r") as f:
                data = json.load(f)
                return ScanResponse(**data)
        except Exception as e:
            logger.warning(f"Failed to load metadata for {scan_id}: {e}")
            return None

    def get_scan_logs(self, scan_id: UUID) -> List[dict]:
        """
        Get logs for a scan including tool outputs and any error messages.
        """
        logs = []
        scan = self.get_scan(scan_id)
        if not scan:
            return logs

        # Add scan status log
        logs.append({
            "timestamp": scan.created_at.isoformat() + "Z" if scan.created_at else None,
            "level": "info",
            "tool": "scanner",
            "message": f"Scan started for target: {scan.target} ({scan.target_type.value})"
        })

        # Add tool-specific logs
        for tool in scan.tools:
            tool_name = tool.tool if isinstance(tool.tool, str) else tool.tool.value

            if tool.started_at:
                logs.append({
                    "timestamp": tool.started_at.isoformat() + "Z" if tool.started_at else None,
                    "level": "info",
                    "tool": tool_name,
                    "message": f"Tool started"
                })

            if tool.status:
                # Always get the string value, handling both enum and string cases
                status_val = tool.status.value if hasattr(tool.status, 'value') else str(tool.status)
                level = "info" if status_val == "completed" else "warning" if status_val == "timeout" else "error" if status_val == "failed" else "info"

                if tool.completed_at:
                    msg = f"Tool {status_val}"
                    if tool.result_count is not None:
                        msg += f" - {tool.result_count} results found"
                    if tool.duration_seconds:
                        msg += f" ({tool.duration_seconds}s)"

                    logs.append({
                        "timestamp": tool.completed_at.isoformat() + "Z" if tool.completed_at else None,
                        "level": level,
                        "tool": tool_name,
                        "message": msg
                    })

            if tool.error_message:
                logs.append({
                    "timestamp": tool.completed_at.isoformat() + "Z" if tool.completed_at else None,
                    "level": "error",
                    "tool": tool_name,
                    "message": f"Error: {tool.error_message}"
                })

        # Try to read any log files in the results directory
        results_dir = Path(settings.results_dir) / str(scan_id)
        if results_dir.exists():
            # Read real-time scan log if it exists
            scan_log_path = results_dir / "scan.log"
            if scan_log_path.exists():
                try:
                    with open(scan_log_path, "r") as f:
                        for line in f:
                            line = line.strip()
                            if not line:
                                continue
                            try:
                                log_entry = json.loads(line)
                                logs.append(log_entry)
                            except json.JSONDecodeError:
                                # Plain text log line
                                logs.append({
                                    "timestamp": None,
                                    "level": "info",
                                    "tool": "scanner",
                                    "message": line
                                })
                except Exception as e:
                    logger.warning(f"Failed to read scan log: {e}")

            # Check for tool output files to add summary
            for json_file in results_dir.glob("*.json"):
                if json_file.name == "metadata.json":
                    continue
                tool_name = json_file.stem
                try:
                    with open(json_file, "r") as f:
                        data = json.load(f)
                        # Add summary of what was found
                        if isinstance(data, dict):
                            summary_parts = []
                            for key in ["emails", "hosts", "ips", "asns", "interesting_urls"]:
                                if key in data and data[key]:
                                    count = len(data[key]) if isinstance(data[key], list) else 1
                                    summary_parts.append(f"{count} {key}")
                            if summary_parts:
                                logs.append({
                                    "timestamp": None,
                                    "level": "info",
                                    "tool": tool_name,
                                    "message": f"Results summary: {', '.join(summary_parts)}"
                                })
                except Exception:
                    pass

        # Add completion log
        if scan.completed_at:
            status_val = scan.status.value if hasattr(scan.status, 'value') else str(scan.status)
            logs.append({
                "timestamp": scan.completed_at.isoformat() + "Z" if scan.completed_at else None,
                "level": "info" if status_val in ["completed", "partial"] else "error",
                "tool": "scanner",
                "message": f"Scan {status_val} - {scan.total_findings or 0} total findings"
            })

        # Sort by timestamp
        logs.sort(key=lambda x: x["timestamp"] or "")

        return logs


# Global instance
job_manager = JobManager()
