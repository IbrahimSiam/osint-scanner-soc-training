"""
OSINT Unified Scanner - Audit Logging
Append-only JSONL audit log for compliance tracking.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List
from uuid import UUID

from loguru import logger

from config.settings import settings
from models.enums import AuditAction, TargetType, ToolName
from models.schemas import AuditEntry


def _get_audit_file() -> Path:
    """Get path to audit log file."""
    logs_dir = Path(settings.logs_dir)
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir / "audit.jsonl"


def log_audit(
    action: AuditAction,
    scan_id: Optional[UUID] = None,
    target: Optional[str] = None,
    target_type: Optional[TargetType] = None,
    tools: Optional[List[ToolName]] = None,
    user: str = "anonymous",
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    details: Optional[dict] = None,
) -> AuditEntry:
    """
    Log an audit entry to the JSONL file.
    """
    entry = AuditEntry(
        timestamp=datetime.utcnow(),
        action=action,
        user=user,
        scan_id=scan_id,
        target=target,
        target_type=target_type,
        tools=tools,
        ip_address=ip_address,
        user_agent=user_agent,
        details=details,
    )

    try:
        audit_file = _get_audit_file()
        with open(audit_file, "a") as f:
            # Convert to JSON-serializable dict
            entry_dict = entry.model_dump(mode="json")
            f.write(json.dumps(entry_dict) + "\n")

        logger.debug(f"Audit logged: {action.value} for scan {scan_id}")
    except Exception as e:
        logger.error(f"Failed to write audit log: {e}")

    return entry


def get_audit_logs(
    scan_id: Optional[UUID] = None,
    action: Optional[AuditAction] = None,
    limit: int = 100,
) -> List[AuditEntry]:
    """
    Read audit logs with optional filtering.
    """
    entries = []
    audit_file = _get_audit_file()

    if not audit_file.exists():
        return entries

    try:
        with open(audit_file, "r") as f:
            for line in f:
                if not line.strip():
                    continue

                try:
                    data = json.loads(line)
                    entry = AuditEntry(**data)

                    # Apply filters
                    if scan_id and entry.scan_id != scan_id:
                        continue
                    if action and entry.action != action:
                        continue

                    entries.append(entry)

                    if len(entries) >= limit:
                        break
                except (json.JSONDecodeError, ValueError) as e:
                    logger.warning(f"Invalid audit log entry: {e}")
                    continue

    except Exception as e:
        logger.error(f"Failed to read audit logs: {e}")

    # Return most recent first
    return list(reversed(entries))


def clear_old_audit_logs(retention_days: int = 30) -> int:
    """
    Remove audit entries older than retention period.
    Returns count of removed entries.
    """
    audit_file = _get_audit_file()
    if not audit_file.exists():
        return 0

    cutoff = datetime.utcnow().timestamp() - (retention_days * 24 * 60 * 60)
    kept_entries = []
    removed_count = 0

    try:
        with open(audit_file, "r") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                    entry_time = datetime.fromisoformat(data.get("timestamp", "")).timestamp()
                    if entry_time >= cutoff:
                        kept_entries.append(line)
                    else:
                        removed_count += 1
                except (json.JSONDecodeError, ValueError):
                    kept_entries.append(line)  # Keep malformed entries

        # Rewrite file with kept entries
        with open(audit_file, "w") as f:
            f.writelines(kept_entries)

        logger.info(f"Removed {removed_count} old audit entries")
    except Exception as e:
        logger.error(f"Failed to clear old audit logs: {e}")

    return removed_count
