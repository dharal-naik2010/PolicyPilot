"""Turn Gemini quota errors into something a person can act on."""

import re


def quota_kind(exc: Exception) -> str | None:
    """'daily', 'per-minute', or None if the error isn't a quota error."""
    quotas = re.findall(r"'quotaId': '([^']+)'", str(exc))
    if not quotas:
        return None
    return "daily" if any("PerDay" in q for q in quotas) else "per-minute"


def describe_error(exc: Exception) -> str:
    """Short error text that keeps the part that matters: which quota was hit."""
    text = str(exc)
    if kind := quota_kind(exc):
        quotas = sorted(set(re.findall(r"'quotaId': '([^']+)'", text)))
        return f"{kind} quota exhausted ({', '.join(quotas)})"
    return f"{type(exc).__name__}: {text[:300]}"
