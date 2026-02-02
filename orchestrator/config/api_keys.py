"""
OSINT Unified Scanner - API Keys Loader
Load and manage API keys from YAML config and environment.
"""

import os
from pathlib import Path
from typing import Optional

import yaml
from loguru import logger

from .settings import settings


# API keys cache
_api_keys: dict = {}


def load_api_keys(config_path: Optional[str] = None) -> dict:
    """
    Load API keys from YAML file and environment variables.
    Environment variables take precedence over YAML config.
    """
    global _api_keys

    # Start with empty dict
    keys = {}

    # Try to load from YAML config
    yaml_path = config_path or Path(settings.config_dir) / "api-keys.yaml"
    if Path(yaml_path).exists():
        try:
            with open(yaml_path, "r") as f:
                yaml_keys = yaml.safe_load(f) or {}
                keys.update(_flatten_keys(yaml_keys))
                logger.info(f"Loaded API keys from {yaml_path}")
        except Exception as e:
            logger.warning(f"Failed to load API keys from YAML: {e}")

    # Override with environment variables
    env_keys = {
        "shodan": settings.shodan_api_key,
        "hunter": settings.hunter_api_key,
        "virustotal": settings.virustotal_api_key,
        "github": settings.github_token,
        "google_api": settings.google_api_key,
        "google_cse": settings.google_cse_id,
        "bing": settings.bing_api_key,
        "censys_id": settings.censys_api_id,
        "censys_secret": settings.censys_api_secret,
        "securitytrails": settings.securitytrails_api_key,
        "ipinfo": settings.ipinfo_token,
    }

    for key, value in env_keys.items():
        if value:
            keys[key] = value

    _api_keys = keys
    logger.info(f"Loaded {len([k for k, v in keys.items() if v])} API keys")
    return keys


def _flatten_keys(nested: dict, prefix: str = "") -> dict:
    """Flatten nested YAML structure to flat dict."""
    result = {}
    for key, value in nested.items():
        new_key = f"{prefix}_{key}" if prefix else key
        if isinstance(value, dict):
            result.update(_flatten_keys(value, new_key))
        else:
            result[new_key] = value
    return result


def get_api_key(name: str) -> Optional[str]:
    """Get a specific API key by name."""
    if not _api_keys:
        load_api_keys()
    return _api_keys.get(name)


def get_tool_api_keys(tool_name: str) -> dict:
    """Get all API keys relevant for a specific tool."""
    if not _api_keys:
        load_api_keys()

    # Tool-specific key mappings
    tool_keys = {
        "theharvester": ["shodan", "hunter", "google_api", "google_cse", "bing", "securitytrails", "censys_id", "censys_secret"],
        "sherlock": [],  # No API keys needed
        "holehe": [],  # No API keys needed
        "spiderfoot": ["shodan", "virustotal", "hunter", "securitytrails", "censys_id", "censys_secret", "ipinfo"],
        "social-analyzer": [],  # No API keys needed
    }

    relevant_keys = tool_keys.get(tool_name, [])
    return {k: v for k, v in _api_keys.items() if k in relevant_keys and v}
