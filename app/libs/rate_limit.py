"""
Rate limiting для SDP.

Вынесен в отдельный модуль, чтобы избежать циклического импорта:
app.py → routes.api → app.py.
"""

from flask import request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address


def _real_ip():
    """Реальный IP клиента с учётом обратного прокси (X-Forwarded-For)."""
    xff = request.headers.get("X-Forwarded-For")
    if xff:
        return xff.split(",")[0].strip()
    return get_remote_address()


limiter = Limiter(
    key_func=_real_ip,
    storage_uri="memory://",
    default_limits=["200 per day", "50 per hour"],
)