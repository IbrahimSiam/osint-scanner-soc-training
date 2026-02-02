"""
OSINT Unified Scanner - Input Validators
Validate and sanitize user inputs to prevent injection attacks.
"""

import re
from typing import Tuple

from models.enums import TargetType


# Prohibited email targets (case-insensitive)
PROHIBITED_EMAILS = {
    "ebrahemsiam@gmail.com",
    "ibrahim.siam@ittihadinvestment.ae",
}

# Validation patterns
EMAIL_PATTERN = re.compile(
    r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
)

DOMAIN_PATTERN = re.compile(
    r'^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z]{2,})+$'
)

USERNAME_PATTERN = re.compile(
    r'^[a-zA-Z0-9_.-]{3,30}$'
)

# Dangerous characters to strip
DANGEROUS_CHARS = re.compile(r'[;&|`$(){}[\]<>\\\'"]')


def sanitize_input(value: str) -> str:
    """Remove potentially dangerous characters from input."""
    # Strip whitespace
    value = value.strip()
    # Remove dangerous shell characters
    value = DANGEROUS_CHARS.sub('', value)
    return value


def validate_email(email: str) -> Tuple[bool, str]:
    """
    Validate email address format.
    Returns (is_valid, error_message).
    """
    email = sanitize_input(email)

    if not email:
        return False, "Email address is required"

    if len(email) > 254:
        return False, "Email address too long (max 254 characters)"

    if not EMAIL_PATTERN.match(email):
        return False, "Invalid email format"

    # Check if email is in prohibited list (case-insensitive)
    if email.lower() in {e.lower() for e in PROHIBITED_EMAILS}:
        return False, "This email address is not permitted for scanning"

    return True, email


def validate_domain(domain: str) -> Tuple[bool, str]:
    """
    Validate domain name format.
    Returns (is_valid, error_message).
    """
    domain = sanitize_input(domain).lower()

    if not domain:
        return False, "Domain is required"

    if len(domain) > 253:
        return False, "Domain too long (max 253 characters)"

    # Remove leading/trailing dots
    domain = domain.strip('.')

    if not DOMAIN_PATTERN.match(domain):
        return False, "Invalid domain format"

    return True, domain


def validate_username(username: str) -> Tuple[bool, str]:
    """
    Validate username format.
    Returns (is_valid, error_message).
    """
    username = sanitize_input(username)

    if not username:
        return False, "Username is required"

    if len(username) < 3:
        return False, "Username too short (min 3 characters)"

    if len(username) > 30:
        return False, "Username too long (max 30 characters)"

    if not USERNAME_PATTERN.match(username):
        return False, "Username can only contain letters, numbers, underscores, dots, and hyphens"

    return True, username


def validate_target(target: str, target_type: TargetType) -> Tuple[bool, str]:
    """
    Validate target based on its type.
    Returns (is_valid, result_or_error).
    """
    validators = {
        TargetType.EMAIL: validate_email,
        TargetType.DOMAIN: validate_domain,
        TargetType.USERNAME: validate_username,
    }

    validator = validators.get(target_type)
    if not validator:
        return False, f"Unknown target type: {target_type}"

    return validator(target)


def detect_target_type(target: str) -> TargetType:
    """
    Auto-detect the target type based on format.
    """
    target = sanitize_input(target)

    # Check if it's an email (contains @)
    if '@' in target and EMAIL_PATTERN.match(target):
        return TargetType.EMAIL

    # Check if it's a domain (contains dots, no @)
    if '.' in target and DOMAIN_PATTERN.match(target):
        return TargetType.DOMAIN

    # Default to username
    return TargetType.USERNAME
