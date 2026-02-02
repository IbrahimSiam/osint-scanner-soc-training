"""
OSINT Unified Scanner - Main Application
FastAPI entry point with CORS, lifespan events, and routing.
"""

import asyncio
import shutil
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from config.settings import settings
from config.api_keys import load_api_keys
from routers.scans import router as scans_router
from routers.results import router as results_router
from routers.reports import router as reports_router
from services.websocket_manager import websocket_manager
from services.job_manager import job_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan events.
    Startup: Load configuration, initialize services.
    Shutdown: Cleanup resources.
    """
    # Startup
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    logger.info(f"Log level: {settings.log_level}")

    # Load API keys
    load_api_keys()

    # Create necessary directories
    from pathlib import Path
    Path(settings.results_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.reports_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.logs_dir).mkdir(parents=True, exist_ok=True)

    logger.info("Application started successfully")

    # Start background cleanup task
    cleanup_task = asyncio.create_task(periodic_cleanup())

    yield

    # Shutdown
    logger.info("Shutting down application...")
    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass


# ===========================================
# Background Tasks
# ===========================================

async def periodic_cleanup():
    """
    Periodically clean up old scan results and reports.
    Runs every hour, removes data older than 24 hours.
    """
    cleanup_interval = 3600  # 1 hour
    max_age_hours = 24

    while True:
        try:
            await asyncio.sleep(cleanup_interval)
            await cleanup_old_data(max_age_hours)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Cleanup task error: {e}")


async def cleanup_old_data(max_age_hours: int = 24):
    """
    Remove scan results and reports older than max_age_hours.
    """
    cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)
    cleaned_count = 0

    # Clean results directory
    results_path = Path(settings.results_dir)
    if results_path.exists():
        for scan_dir in results_path.iterdir():
            if scan_dir.is_dir():
                try:
                    # Check modification time
                    mtime = datetime.fromtimestamp(scan_dir.stat().st_mtime)
                    if mtime < cutoff:
                        shutil.rmtree(scan_dir)
                        cleaned_count += 1
                except Exception as e:
                    logger.warning(f"Failed to clean {scan_dir}: {e}")

    # Clean reports directory
    reports_path = Path(settings.reports_dir)
    if reports_path.exists():
        for scan_dir in reports_path.iterdir():
            if scan_dir.is_dir():
                try:
                    mtime = datetime.fromtimestamp(scan_dir.stat().st_mtime)
                    if mtime < cutoff:
                        shutil.rmtree(scan_dir)
                        cleaned_count += 1
                except Exception as e:
                    logger.warning(f"Failed to clean {scan_dir}: {e}")

    if cleaned_count > 0:
        logger.info(f"Cleaned up {cleaned_count} old scan directories")


# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    description="SOC Team Training Platform for OSINT Reconnaissance. **TRAINING USE ONLY**",
    version=settings.app_version,
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ===========================================
# Rate Limiting Middleware
# ===========================================

# Simple in-memory rate limiter for scans
_scan_requests = {}  # IP -> list of request timestamps
_RATE_LIMIT_WINDOW = 60  # seconds
_RATE_LIMIT_MAX_REQUESTS = 10  # max scans per minute per IP


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """
    Rate limit scan requests to prevent abuse.
    Limits: 10 scans per minute per IP address.
    """
    # Only rate limit scan creation
    if request.method == "POST" and request.url.path == "/api/scan":
        client_ip = request.client.host if request.client else "unknown"
        now = datetime.utcnow()

        # Clean old entries
        if client_ip in _scan_requests:
            cutoff = now - timedelta(seconds=_RATE_LIMIT_WINDOW)
            _scan_requests[client_ip] = [
                ts for ts in _scan_requests[client_ip]
                if ts > cutoff
            ]
        else:
            _scan_requests[client_ip] = []

        # Check rate limit
        if len(_scan_requests[client_ip]) >= _RATE_LIMIT_MAX_REQUESTS:
            logger.warning(f"Rate limit exceeded for {client_ip}")
            return JSONResponse(
                status_code=429,
                content={
                    "detail": {
                        "error": "rate_limit_exceeded",
                        "message": f"Too many scan requests. Limit: {_RATE_LIMIT_MAX_REQUESTS} per minute.",
                    }
                },
            )

        # Record this request
        _scan_requests[client_ip].append(now)

    response = await call_next(request)
    return response


# ===========================================
# Health Check Endpoint
# ===========================================

@app.get("/health", tags=["Health"])
async def health_check():
    """
    Health check endpoint for container orchestration.
    """
    return {
        "status": "healthy",
        "version": settings.app_version,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }


@app.get("/", tags=["Root"])
async def root():
    """
    Root endpoint with API information.
    """
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/health",
        "notice": "TRAINING USE ONLY - For authorized security training purposes",
    }


# ===========================================
# Register Routers
# ===========================================

app.include_router(scans_router)
app.include_router(results_router)
app.include_router(reports_router)


# ===========================================
# WebSocket Endpoints
# ===========================================

@app.websocket("/ws/scan/{scan_id}")
async def websocket_scan_progress(websocket: WebSocket, scan_id: str):
    """
    WebSocket endpoint for real-time scan progress updates.

    Messages sent to client:
    - scan_status: Current scan status and progress
    - tool_started: Tool execution started
    - tool_progress: Tool execution progress (if supported)
    - tool_completed: Tool execution completed with results
    - scan_completed: All tools finished, final status
    - error: Error messages

    Messages received from client:
    - cancel: Cancel the running scan
    - status: Request current status
    """
    try:
        scan_uuid = UUID(scan_id)
    except ValueError:
        await websocket.close(code=4000, reason="Invalid scan ID format")
        return

    # Accept connection
    await websocket.accept()

    # Register connection
    await websocket_manager.connect(scan_uuid, websocket)

    logger.info(f"WebSocket connected for scan {scan_id}")

    # Send current scan status
    scan = job_manager.get_scan(scan_uuid)
    if scan:
        await websocket.send_json({
            "type": "scan_status",
            "data": scan.model_dump(mode="json"),
        })
    else:
        await websocket.send_json({
            "type": "error",
            "message": f"Scan {scan_id} not found",
        })

    try:
        # Listen for client messages
        while True:
            try:
                data = await websocket.receive_json()
                message_type = data.get("type")

                if message_type == "cancel":
                    # Cancel the scan
                    result = await job_manager.cancel_scan(scan_uuid)
                    if result:
                        await websocket.send_json({
                            "type": "scan_cancelled",
                            "data": result.model_dump(mode="json"),
                        })
                    else:
                        await websocket.send_json({
                            "type": "error",
                            "message": "Failed to cancel scan",
                        })

                elif message_type == "status":
                    # Send current status
                    scan = job_manager.get_scan(scan_uuid)
                    if scan:
                        await websocket.send_json({
                            "type": "scan_status",
                            "data": scan.model_dump(mode="json"),
                        })

            except WebSocketDisconnect:
                # Client disconnected, exit loop cleanly
                break
            except Exception as e:
                # Check if it's a disconnect-related error
                if "disconnect" in str(e).lower() or "closed" in str(e).lower():
                    break
                logger.warning(f"Error processing WebSocket message: {e}")
                break  # Exit on any error to prevent infinite loop

    except WebSocketDisconnect:
        logger.debug(f"WebSocket disconnected for scan {scan_id}")
    finally:
        # Unregister connection
        websocket_manager.disconnect(scan_uuid, websocket)
