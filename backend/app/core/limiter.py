"""Shared rate limiter (P0-09).

Defined in its own module so routers can import it without a circular
import through ``app.main``.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
