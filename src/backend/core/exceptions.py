"""Custom domain exceptions and FastAPI error handlers."""

from __future__ import annotations


class VoiceGuardError(Exception):
    """Base exception for VoiceGuard AI domain errors."""

    def __init__(self, message: str, status_code: int = 400, code: str = "VOICEGUARD_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class ValidationError(VoiceGuardError):
    def __init__(self, message: str, code: str = "VALIDATION_ERROR") -> None:
        super().__init__(message, status_code=422, code=code)


class NotFoundError(VoiceGuardError):
    def __init__(self, message: str, code: str = "NOT_FOUND") -> None:
        super().__init__(message, status_code=404, code=code)


class ConflictError(VoiceGuardError):
    def __init__(self, message: str, code: str = "CONFLICT") -> None:
        super().__init__(message, status_code=409, code=code)


class InvariantViolationError(VoiceGuardError):
    def __init__(self, message: str, code: str = "INVARIANT_VIOLATION") -> None:
        super().__init__(message, status_code=500, code=code)


class EvaluationProviderError(VoiceGuardError):
    def __init__(self, message: str, code: str = "EVALUATION_PROVIDER_ERROR") -> None:
        super().__init__(message, status_code=502, code=code)


class RateLimitExceededError(VoiceGuardError):
    def __init__(self, message: str = "Rate limit exceeded. Try again later.") -> None:
        super().__init__(message, status_code=429, code="RATE_LIMIT_EXCEEDED")
