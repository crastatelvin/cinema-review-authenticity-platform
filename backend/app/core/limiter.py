"""Shared rate limiter (P0-09).

Defined in its own module so routers can import it without a circular
import through ``app.main``.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

# headers_enabled: SlowAPI writes X-RateLimit-Limit/Remaining/Reset (P1-39).
limiter = Limiter(key_func=get_remote_address, headers_enabled=True)
