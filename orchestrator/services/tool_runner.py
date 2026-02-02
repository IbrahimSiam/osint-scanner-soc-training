"""
OSINT Unified Scanner - Tool Runner
Execute OSINT tools in isolated Docker containers.
"""

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import UUID

import docker
from docker.errors import ContainerError, ImageNotFound, APIError
from loguru import logger

from config.settings import settings
from models.enums import TargetType, ToolName, ToolStatus


class ToolRunner:
    """
    Manages execution of OSINT tools in Docker containers.
    Each tool runs in isolation with resource limits.
    """

    # Container configurations per tool
    # All tools have 15 minute max timeout for thorough scanning
    TOOL_CONFIGS = {
        ToolName.THEHARVESTER: {
            "image": "osint-unified-scanner-theharvester",
            "mem_limit": "512m",
            "cpu_quota": 50000,  # 0.5 CPU
            "timeout": 900,  # 15 minutes
        },
        ToolName.SHERLOCK: {
            "image": "osint-unified-scanner-sherlock",
            "mem_limit": "256m",
            "cpu_quota": 50000,
            "timeout": 900,  # 15 minutes
        },
        ToolName.HOLEHE: {
            "image": "osint-unified-scanner-holehe",
            "mem_limit": "512m",  # Increased for thorough checks
            "cpu_quota": 50000,
            "timeout": 900,  # 15 minutes
        },
        ToolName.SPIDERFOOT: {
            "image": "osint-unified-scanner-spiderfoot",
            "mem_limit": "1g",
            "cpu_quota": 100000,
            "timeout": 900,  # 15 minutes
        },
        ToolName.SOCIAL_ANALYZER: {
            "image": "osint-unified-scanner-social-analyzer",
            "mem_limit": "512m",
            "cpu_quota": 50000,
            "timeout": 900,  # 15 minutes
        },
        ToolName.RECON_NG: {
            "image": "osint-unified-scanner-recon-ng",
            "mem_limit": "512m",
            "cpu_quota": 50000,
            "timeout": 900,  # 15 minutes
        },
        ToolName.PHOTON: {
            "image": "osint-unified-scanner-photon",
            "mem_limit": "512m",
            "cpu_quota": 50000,
            "timeout": 900,  # 15 minutes
        },
        ToolName.AMASS: {
            "image": "osint-unified-scanner-amass",
            "mem_limit": "1g",
            "cpu_quota": 100000,  # 1.0 CPU - Amass is resource intensive
            "timeout": 900,  # 15 minutes
        },
        ToolName.OSRFRAMEWORK: {
            "image": "osint-unified-scanner-osrframework",
            "mem_limit": "512m",
            "cpu_quota": 50000,
            "timeout": 900,  # 15 minutes
        },
        ToolName.H8MAIL: {
            "image": "osint-unified-scanner-h8mail",
            "mem_limit": "512m",
            "cpu_quota": 50000,
            "timeout": 900,  # 15 minutes - breach database search
        },
    }

    def __init__(self):
        self._client = None

    @property
    def client(self):
        """Lazy initialization of Docker client."""
        if self._client is None:
            try:
                self._client = docker.from_env()
            except Exception as e:
                logger.warning(f"Failed to initialize Docker client: {e}")
                raise
        return self._client

    async def run_tool(
        self,
        tool: ToolName,
        target: str,
        target_type: "TargetType",
        scan_id: UUID,
        options: Optional[dict] = None,
    ) -> dict:
        """
        Run a single OSINT tool and return results.

        Args:
            tool: Which tool to run
            target: Target to scan (email, domain, or username)
            target_type: Type of target (email, domain, username)
            scan_id: UUID of the parent scan
            options: Tool-specific options

        Returns:
            dict with status, duration, result_count, error_message
        """
        config = self.TOOL_CONFIGS.get(tool)
        if not config:
            return {
                "status": ToolStatus.FAILED,
                "duration_seconds": 0,
                "result_count": 0,
                "error_message": f"Unknown tool: {tool}",
            }

        # Prepare output path
        output_dir = Path(settings.results_dir) / str(scan_id)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = f"/output/{scan_id}/{tool.value}.json"

        # Build command arguments
        command = [target, output_file]

        # OSRFramework needs target_type as 3rd argument
        if tool == ToolName.OSRFRAMEWORK:
            command.append(target_type.value)

        if options:
            # Add tool-specific options
            if tool == ToolName.THEHARVESTER and "sources" in options:
                command.append(options["sources"])
            elif tool == ToolName.SHERLOCK and "timeout" in options:
                command.append(str(options["timeout"]))

        start_time = datetime.utcnow()
        container = None
        log_file_path = output_dir / "scan.log"

        try:
            logger.info(f"Starting {tool.value} for scan {scan_id}")

            # Write initial log entry
            self._write_scan_log(log_file_path, tool.value, "info",
                f"Starting {tool.value} (timeout: {config['timeout']}s, memory: {config['mem_limit']})")

            # Run container
            # NOTE: We use host_results_dir because we're spawning containers via Docker socket
            # from the host, so paths must be HOST paths, not container paths
            container = self.client.containers.run(
                image=config["image"],
                command=command,
                volumes={
                    settings.host_results_dir: {
                        "bind": "/output",
                        "mode": "rw",
                    },
                    settings.host_config_dir: {
                        "bind": "/config",
                        "mode": "ro",
                    },
                },
                network="osint-unified-scanner_osint-network",
                mem_limit=config["mem_limit"],
                cpu_period=100000,
                cpu_quota=config["cpu_quota"],
                detach=True,
                remove=False,  # Don't auto-remove so we can get logs
            )

            # Start background task to stream container logs
            log_task = asyncio.create_task(
                self._stream_container_logs(container, tool.value, log_file_path)
            )

            # Wait for completion with timeout
            try:
                result = await asyncio.wait_for(
                    asyncio.to_thread(container.wait),
                    timeout=config["timeout"]
                )
                exit_code = result.get("StatusCode", -1)
            except asyncio.TimeoutError:
                logger.warning(f"{tool.value} timed out after {config['timeout']}s")
                self._write_scan_log(log_file_path, tool.value, "warning",
                    f"Timeout after {config['timeout']} seconds")
                container.kill()
                log_task.cancel()
                return {
                    "status": ToolStatus.TIMEOUT,
                    "duration_seconds": config["timeout"],
                    "result_count": 0,
                    "error_message": f"Timeout after {config['timeout']} seconds",
                }
            finally:
                log_task.cancel()

            duration = int((datetime.utcnow() - start_time).total_seconds())

            # Check result
            if exit_code == 0:
                # Count results from output file
                result_count = await self._count_results(output_dir / f"{tool.value}.json")
                logger.info(f"{tool.value} completed with {result_count} results")
                return {
                    "status": ToolStatus.COMPLETED,
                    "duration_seconds": duration,
                    "result_count": result_count,
                    "error_message": None,
                }
            else:
                # Get container logs for error
                logs = container.logs(tail=50).decode("utf-8", errors="ignore")
                logger.error(f"{tool.value} failed with exit code {exit_code}")
                return {
                    "status": ToolStatus.FAILED,
                    "duration_seconds": duration,
                    "result_count": 0,
                    "error_message": f"Exit code {exit_code}: {logs[:200]}",
                }

        except ImageNotFound:
            logger.error(f"Image not found: {config['image']}")
            return {
                "status": ToolStatus.FAILED,
                "duration_seconds": 0,
                "result_count": 0,
                "error_message": f"Tool image not built: {config['image']}",
            }

        except APIError as e:
            logger.error(f"Docker API error: {e}")
            return {
                "status": ToolStatus.FAILED,
                "duration_seconds": 0,
                "result_count": 0,
                "error_message": f"Docker error: {str(e)[:200]}",
            }

        except Exception as e:
            logger.exception(f"Unexpected error running {tool.value}")
            return {
                "status": ToolStatus.FAILED,
                "duration_seconds": 0,
                "result_count": 0,
                "error_message": str(e)[:200],
            }

        finally:
            # Clean up container
            if container:
                try:
                    container.remove(force=True)
                except Exception:
                    pass

    async def _count_results(self, output_path: Path) -> int:
        """Count results from tool output file."""
        try:
            import json

            if not output_path.exists():
                return 0

            with open(output_path, "r") as f:
                data = json.load(f)

            # Different counting strategies per tool output format
            if isinstance(data, list):
                return len(data)
            elif isinstance(data, dict):
                # Check for summary.total_findings first (Photon, etc.)
                if "summary" in data and isinstance(data["summary"], dict):
                    total = data["summary"].get("total_findings")
                    if total is not None and total > 0:
                        return total

                # Count various result fields (different naming conventions)
                count = 0
                # Standard keys
                for key in ["emails", "hosts", "ips", "sites", "profiles", "results",
                           "subdomains", "accounts", "findings"]:
                    if key in data:
                        val = data[key]
                        if isinstance(val, list):
                            count += len(val)
                        elif isinstance(val, dict):
                            count += len(val)

                # Tool-specific keys (Photon format: emails_found, urls_found, etc.)
                for key in ["emails_found", "social_accounts", "javascript_files",
                           "api_endpoints", "secrets_found", "dns_data"]:
                    if key in data:
                        val = data[key]
                        if isinstance(val, list):
                            count += len(val)

                # Handle nested url structures (Photon: urls_found.internal/external)
                if "urls_found" in data and isinstance(data["urls_found"], dict):
                    for url_type in ["internal", "external", "with_params"]:
                        if url_type in data["urls_found"]:
                            urls = data["urls_found"][url_type]
                            if isinstance(urls, list):
                                count += len(urls)

                # Handle nested files structures (Photon: files_found.documents/images)
                if "files_found" in data and isinstance(data["files_found"], dict):
                    for file_type in ["documents", "images", "other"]:
                        if file_type in data["files_found"]:
                            files = data["files_found"][file_type]
                            if isinstance(files, list):
                                count += len(files)

                return count if count > 0 else 1
            return 1
        except Exception as e:
            logger.warning(f"Failed to count results: {e}")
            return 0

    def check_tool_available(self, tool: ToolName) -> bool:
        """Check if a tool's Docker image is available."""
        config = self.TOOL_CONFIGS.get(tool)
        if not config:
            return False

        try:
            self.client.images.get(config["image"])
            return True
        except ImageNotFound:
            return False

    def _write_scan_log(self, log_path: Path, tool: str, level: str, message: str) -> None:
        """Write a log entry to the scan log file."""
        import json
        try:
            log_entry = {
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "level": level,
                "tool": tool,
                "message": message
            }
            with open(log_path, "a") as f:
                f.write(json.dumps(log_entry) + "\n")
        except Exception as e:
            logger.warning(f"Failed to write scan log: {e}")

    async def _stream_container_logs(self, container, tool: str, log_path: Path) -> None:
        """Stream container logs and write progress to scan log file."""
        import re
        try:
            last_log_time = datetime.utcnow()
            seen_lines = set()

            while True:
                await asyncio.sleep(2)  # Check logs every 2 seconds

                try:
                    # Get recent logs
                    logs = container.logs(tail=20).decode("utf-8", errors="ignore")

                    for line in logs.split("\n"):
                        line = line.strip()
                        if not line or line in seen_lines:
                            continue

                        seen_lines.add(line)

                        # Parse progress from different tools
                        progress_msg = self._parse_tool_progress(tool, line)
                        if progress_msg:
                            self._write_scan_log(log_path, tool, "info", progress_msg)

                except Exception as e:
                    # Container might have stopped
                    break

        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.warning(f"Error streaming logs: {e}")

    def _parse_tool_progress(self, tool: str, line: str) -> Optional[str]:
        """Parse tool output to extract meaningful progress messages."""
        import re

        # Skip empty or common noise lines
        if not line or len(line) < 5:
            return None

        # Tool-specific parsing
        if tool == "holehe":
            # Holehe outputs: [+] site.com or [x] site.com or [-] site.com
            if line.startswith("[+]"):
                match = re.search(r'\[\+\]\s+(\S+)', line)
                if match:
                    return f"✓ Found registration: {match.group(1)}"
            elif "Email used" in line:
                return line
            elif "Checking" in line.lower():
                return line

        elif tool == "spiderfoot":
            # SpiderFoot outputs module progress
            if "Running module" in line or "module" in line.lower():
                return line
            elif "Scanning" in line:
                return line
            elif "Found" in line:
                return line
            elif "Starting" in line and "scan" in line.lower():
                return line

        elif tool == "sherlock":
            # Sherlock outputs: [+] site: url or [-] site: Not Found
            if line.startswith("[+]"):
                return f"✓ {line[3:].strip()}"
            elif "Checking username" in line:
                return line

        elif tool == "theharvester":
            # theHarvester progress
            if "Searching" in line:
                return line
            elif "found:" in line.lower():
                return line
            elif "[*]" in line:
                return line[3:].strip() if line.startswith("[*]") else line

        elif tool == "social_analyzer":
            # Social analyzer progress
            if "Checking" in line or "Found" in line:
                return line

        elif tool == "recon_ng":
            # Recon-ng progress
            if "[*]" in line:
                return line[3:].strip() if line.startswith("[*]") else line
            elif "[+]" in line:
                return f"✓ {line[3:].strip()}" if line.startswith("[+]") else line
            elif "Running module" in line or "Installing" in line:
                return line
            elif "completed" in line.lower():
                return line
            elif "Hosts found" in line or "Contacts found" in line:
                return line

        elif tool == "h8mail":
            # h8mail progress - Email breach hunting
            if "Found" in line or "found" in line:
                return f"✓ {line}"
            elif "Breach" in line or "breach" in line:
                return line
            elif "Password" in line.lower() or "leaked" in line.lower():
                return f"⚠ {line}"
            elif "[*]" in line:
                return line[3:].strip() if line.startswith("[*]") else line
            elif "Querying" in line or "Searching" in line:
                return line
            elif "Source:" in line or "source:" in line:
                return line

        return None


# Global instance
tool_runner = ToolRunner()
