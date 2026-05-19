"""Common SSE error codes for streaming endpoints.

Frontend uses these codes to display localized error messages.
"""

from __future__ import annotations


class SSEErrorCode:
    """Standard error codes for SSE streaming endpoints."""

    BUDGET_EXCEEDED = "budget_exceeded"   # Daily Groq token limit hit
    UPSTREAM_ERROR = "upstream_error"      # Groq API failed mid-stream
    VALIDATION_ERROR = "validation_error"  # Bad input from client
