"""Custom exception classes for the LongMarkdownTranslator project.

These exceptions separate configuration errors from I/O and persistence
errors, allowing the application entry layer to decide whether to exit,
retry, or continue with degraded behavior.
"""

from __future__ import annotations


class ConfigError(Exception):
    """Raised for configuration-related fatal errors.

    Examples include missing API keys, invalid model selection, or
    missing required language configuration.
    """


class WorkspaceInitError(Exception):
    """Raised when initializing translation workspace fails."""


class MarkdownIOError(Exception):
    """Raised when reading or writing markdown-related files fails."""


class ResultBlockWriteError(Exception):
    """Raised when writing result block JSON fails."""


