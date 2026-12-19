"""Application-level errors shared across gateway and network layers."""

from __future__ import annotations

from typing import Any


class ErrorCode:
    """Machine-readable error codes used in HTTP errors and AG-UI RUN_ERROR."""

    INVALID_REQUEST = "INVALID_REQUEST"
    THREAD_NOT_FOUND = "THREAD_NOT_FOUND"
    THREAD_EXISTS = "THREAD_EXISTS"
    THREAD_BUSY = "THREAD_BUSY"
    RUN_NOT_FOUND = "RUN_NOT_FOUND"
    RUN_EXISTS = "RUN_EXISTS"
    UNSUPPORTED_PROTOCOL_VERSION = "UNSUPPORTED_PROTOCOL_VERSION"
    PROVIDER_ERROR = "PROVIDER_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class AppError(Exception):
    """Error that maps directly to an HTTP error response."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
