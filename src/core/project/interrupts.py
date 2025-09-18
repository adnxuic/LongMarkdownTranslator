"""
Thread-safe interrupt controller for translation workflow.

Provides a process-wide interrupt flag that can be toggled by the GUI or CLI
to request a graceful stop of ongoing translation tasks.
"""

from __future__ import annotations

import threading


_INTERRUPT_EVENT: threading.Event | None = None


def _ensure_event() -> threading.Event:
    """Lazily create and return the global interrupt event."""
    global _INTERRUPT_EVENT
    if _INTERRUPT_EVENT is None:
        _INTERRUPT_EVENT = threading.Event()
    return _INTERRUPT_EVENT


def request_interrupt() -> None:
    """Set the interrupt flag to request a graceful stop."""
    _ensure_event().set()


def clear_interrupt() -> None:
    """Clear the interrupt flag before starting a new translation run."""
    _ensure_event().clear()


def is_interrupted() -> bool:
    """Return True if an interrupt has been requested."""
    return _ensure_event().is_set()


