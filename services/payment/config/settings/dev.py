"""Development settings: convenient, verbose, not for production."""
from .base import *  # noqa: F401,F403

DEBUG = True
ALLOWED_HOSTS = ["*"]

# Why: in dev we want full tracebacks and permissive hosts. Nothing here should
# ever be relied on in production — prod.py locks all of this down.
