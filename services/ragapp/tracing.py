"""Optional Langfuse tracing. No-op unless LANGFUSE_PUBLIC_KEY/SECRET_KEY are set."""

from __future__ import annotations

import logging
import os
from contextlib import contextmanager

log = logging.getLogger(__name__)
_lf = None
_enabled = bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))

if _enabled:
    try:
        from langfuse import get_client

        _lf = get_client()  # reads LANGFUSE_* env (incl. LANGFUSE_HOST / LANGFUSE_BASE_URL)
        log.info("langfuse tracing enabled")
    except Exception as exc:  # tracing must never break serving
        log.warning("langfuse disabled: %s", exc)
        _lf = None


class _Noop:
    def update(self, **_):
        return None


@contextmanager
def observation(name: str, as_type: str = "span", **kwargs):
    if _lf is None:
        yield _Noop()
        return
    with _lf.start_as_current_observation(name=name, as_type=as_type, **kwargs) as obs:
        yield obs


def trace_url() -> str | None:
    """Link to the current trace in the Langfuse UI, or None when tracing is off."""
    if _lf is None:
        return None
    try:
        url = _lf.get_trace_url()
    except Exception as exc:  # e.g. Langfuse unreachable: never fail the request
        log.debug("no trace url: %s", exc)
        return None
    public = os.getenv("LANGFUSE_PUBLIC_URL")
    host = (os.getenv("LANGFUSE_BASE_URL") or os.getenv("LANGFUSE_HOST") or "").rstrip("/")
    if url and public and host and url.startswith(host):
        url = public.rstrip("/") + url[len(host):]
    return url


def flush() -> None:
    if _lf is not None:
        _lf.flush()
