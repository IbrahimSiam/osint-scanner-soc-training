"""
OSINT Unified Scanner - Settings
Pydantic settings with environment variable loading.
"""

from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings from environment variables"""

    # General
    app_name: str = "OSINT Unified Scanner"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"

    # Scan configuration
    scan_timeout: int = 300  # 5 minutes default
    max_concurrent_scans: int = 5
    results_retention_hours: int = 24

    # Paths (use scan_* prefix to avoid conflict with Python packages)
    results_dir: str = "/app/scan_results"
    reports_dir: str = "/app/scan_reports"
    logs_dir: str = "/app/logs"
    config_dir: str = "/app/external_config"

    # Host paths for Docker volume mounts (when spawning tool containers)
    # These MUST be the HOST paths since we use Docker socket from host
    # Set via environment: HOST_RESULTS_DIR, HOST_CONFIG_DIR
    host_results_dir: str = "/tmp/osint-results"  # Fallback, should be set via env
    host_config_dir: str = "/tmp/osint-config"  # Fallback, should be set via env

    # Tool defaults
    theharvester_sources: str = "google,bing,duckduckgo,yahoo"
    sherlock_timeout: int = 60
    spiderfoot_scan_type: str = "all"

    # API Keys (optional)
    shodan_api_key: Optional[str] = None
    hunter_api_key: Optional[str] = None
    virustotal_api_key: Optional[str] = None
    github_token: Optional[str] = None
    google_api_key: Optional[str] = None
    google_cse_id: Optional[str] = None
    bing_api_key: Optional[str] = None
    censys_api_id: Optional[str] = None
    censys_api_secret: Optional[str] = None
    securitytrails_api_key: Optional[str] = None
    ipinfo_token: Optional[str] = None

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
    }


# Global settings instance
settings = Settings()
