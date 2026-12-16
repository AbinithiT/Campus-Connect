"""Validators for Kongu Engineering College institutional email enforcement."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email


def get_allowed_email_domains() -> list[str]:
    return getattr(
        settings,
        "ALLOWED_INSTITUTIONAL_EMAIL_DOMAINS",
        ["kongu.edu", "kongu.ac.in"],
    )


def validate_institutional_email(value: str) -> str:
    """Validate that an email address belongs to an approved college domain."""
    if not value or not isinstance(value, str):
        raise ValidationError("College email ID is required.")

    cleaned = value.strip().lower()
    validate_email(cleaned)

    domain = cleaned.rsplit("@", 1)[-1]
    allowed = get_allowed_email_domains()
    if domain not in allowed:
        domains_str = ", ".join(f"@{d}" for d in allowed)
        raise ValidationError(
            f"Only official college email IDs ({domains_str}) are permitted."
        )
    return cleaned
