"""
OSINT Unified Scanner - WebSocket Manager
Manage WebSocket connections for real-time scan progress updates.
"""

from datetime import datetime
from typing import Dict, List, Optional
from uuid import UUID

from fastapi import WebSocket
from loguru import logger


class ConnectionManager:
    """
    Manages WebSocket connections per scan_id.
    Allows broadcasting progress updates to all connected clients.
    """

    def __init__(self):
        # Map scan_id -> list of connected WebSockets
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, scan_id: UUID, websocket: WebSocket) -> None:
        """
        Register a WebSocket connection for a specific scan.
        Note: Connection should already be accepted before calling this.
        """
        scan_key = str(scan_id)

        if scan_key not in self.active_connections:
            self.active_connections[scan_key] = []

        self.active_connections[scan_key].append(websocket)
        logger.info(f"WebSocket registered for scan {scan_id}")

        # Send connection confirmation
        await self.send_personal(
            websocket,
            {
                "type": "connected",
                "scan_id": scan_key,
                "timestamp": datetime.utcnow().isoformat() + "Z",
            }
        )

    def disconnect(self, scan_id: UUID, websocket: WebSocket) -> None:
        """
        Remove a WebSocket connection.
        """
        scan_key = str(scan_id)

        if scan_key in self.active_connections:
            if websocket in self.active_connections[scan_key]:
                self.active_connections[scan_key].remove(websocket)
                logger.info(f"WebSocket disconnected for scan {scan_id}")

            # Clean up empty lists
            if not self.active_connections[scan_key]:
                del self.active_connections[scan_key]

    async def send_personal(self, websocket: WebSocket, message: dict) -> None:
        """
        Send a message to a specific WebSocket.
        """
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Failed to send WebSocket message: {e}")

    async def broadcast(self, scan_id: UUID, message: dict) -> None:
        """
        Broadcast a message to all clients watching a specific scan.
        """
        scan_key = str(scan_id)

        if scan_key not in self.active_connections:
            return

        # Add timestamp if not present
        if "timestamp" not in message:
            message["timestamp"] = datetime.utcnow().isoformat() + "Z"

        # Send to all connections, removing failed ones
        disconnected = []
        for websocket in self.active_connections[scan_key]:
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.warning(f"WebSocket send failed, marking for removal: {e}")
                disconnected.append(websocket)

        # Remove failed connections
        for ws in disconnected:
            self.active_connections[scan_key].remove(ws)

    async def broadcast_tool_started(
        self,
        scan_id: UUID,
        tool: str,
    ) -> None:
        """Broadcast that a tool has started."""
        await self.broadcast(scan_id, {
            "type": "tool_started",
            "scan_id": str(scan_id),
            "tool": tool,
        })

    async def broadcast_tool_progress(
        self,
        scan_id: UUID,
        tool: str,
        percent: int,
        message: Optional[str] = None,
    ) -> None:
        """Broadcast tool progress update."""
        await self.broadcast(scan_id, {
            "type": "tool_progress",
            "scan_id": str(scan_id),
            "tool": tool,
            "percent": percent,
            "message": message,
        })

    async def broadcast_tool_completed(
        self,
        scan_id: UUID,
        tool: str,
        status: str,
        result_count: int = 0,
        duration_seconds: int = 0,
        error_message: Optional[str] = None,
    ) -> None:
        """Broadcast that a tool has completed."""
        msg = {
            "type": "tool_completed",
            "scan_id": str(scan_id),
            "tool": tool,
            "status": status,
            "result_count": result_count,
            "duration_seconds": duration_seconds,
        }
        if error_message:
            msg["error_message"] = error_message

        await self.broadcast(scan_id, msg)

    async def broadcast_scan_completed(
        self,
        scan_id: UUID,
        status: str,
        total_findings: int = 0,
        tools_completed: int = 0,
        tools_failed: int = 0,
        duration_seconds: int = 0,
    ) -> None:
        """Broadcast that the entire scan has completed."""
        await self.broadcast(scan_id, {
            "type": "scan_completed",
            "scan_id": str(scan_id),
            "status": status,
            "total_findings": total_findings,
            "tools_completed": tools_completed,
            "tools_failed": tools_failed,
            "duration_seconds": duration_seconds,
        })

    async def broadcast_error(
        self,
        scan_id: UUID,
        error: str,
        message: str,
    ) -> None:
        """Broadcast an error message."""
        await self.broadcast(scan_id, {
            "type": "error",
            "scan_id": str(scan_id),
            "error": error,
            "message": message,
        })

    def get_connection_count(self, scan_id: UUID) -> int:
        """Get number of connections for a scan."""
        scan_key = str(scan_id)
        return len(self.active_connections.get(scan_key, []))

    def cleanup_scan(self, scan_id: UUID) -> None:
        """Remove all connections for a scan (after completion)."""
        scan_key = str(scan_id)
        if scan_key in self.active_connections:
            del self.active_connections[scan_key]
            logger.info(f"Cleaned up WebSocket connections for scan {scan_id}")


# Global instance
websocket_manager = ConnectionManager()
