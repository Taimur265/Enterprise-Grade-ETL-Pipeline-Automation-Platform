"""
Custom exceptions for the ETL Platform.
"""
from typing import Any, Optional


class ETLPlatformException(Exception):
    """Base exception for ETL Platform errors."""

    def __init__(
        self,
        message: str,
        error_code: str = "ETL_ERROR",
        status_code: int = 500,
        details: Optional[Any] = None
    ):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details
        super().__init__(self.message)


class AuthenticationError(ETLPlatformException):
    """Authentication related errors."""

    def __init__(self, message: str = "Authentication failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="AUTH_ERROR",
            status_code=401,
            details=details
        )


class AuthorizationError(ETLPlatformException):
    """Authorization related errors."""

    def __init__(self, message: str = "Access denied", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="AUTHZ_ERROR",
            status_code=403,
            details=details
        )


class NotFoundError(ETLPlatformException):
    """Resource not found errors."""

    def __init__(self, message: str = "Resource not found", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="NOT_FOUND",
            status_code=404,
            details=details
        )


class ValidationError(ETLPlatformException):
    """Data validation errors."""

    def __init__(self, message: str = "Validation failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="VALIDATION_ERROR",
            status_code=422,
            details=details
        )


class ConflictError(ETLPlatformException):
    """Resource conflict errors."""

    def __init__(self, message: str = "Resource conflict", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="CONFLICT",
            status_code=409,
            details=details
        )


class RateLimitError(ETLPlatformException):
    """Rate limiting errors."""

    def __init__(self, message: str = "Rate limit exceeded", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="RATE_LIMIT",
            status_code=429,
            details=details
        )


class ExtractionError(ETLPlatformException):
    """Data extraction errors."""

    def __init__(self, message: str = "Extraction failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="EXTRACTION_ERROR",
            status_code=500,
            details=details
        )


class TransformationError(ETLPlatformException):
    """Data transformation errors."""

    def __init__(self, message: str = "Transformation failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="TRANSFORMATION_ERROR",
            status_code=500,
            details=details
        )


class LoadingError(ETLPlatformException):
    """Data loading errors."""

    def __init__(self, message: str = "Loading failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="LOADING_ERROR",
            status_code=500,
            details=details
        )


class PipelineError(ETLPlatformException):
    """Pipeline execution errors."""

    def __init__(self, message: str = "Pipeline execution failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="PIPELINE_ERROR",
            status_code=500,
            details=details
        )


class ConnectionError(ETLPlatformException):
    """Connection related errors."""

    def __init__(self, message: str = "Connection failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="CONNECTION_ERROR",
            status_code=503,
            details=details
        )


class ConfigurationError(ETLPlatformException):
    """Configuration related errors."""

    def __init__(self, message: str = "Configuration error", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="CONFIG_ERROR",
            status_code=500,
            details=details
        )


class StorageError(ETLPlatformException):
    """Storage related errors."""

    def __init__(self, message: str = "Storage operation failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="STORAGE_ERROR",
            status_code=500,
            details=details
        )


class EncryptionError(ETLPlatformException):
    """Encryption/Decryption errors."""

    def __init__(self, message: str = "Encryption operation failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="ENCRYPTION_ERROR",
            status_code=500,
            details=details
        )


class SchedulingError(ETLPlatformException):
    """Scheduling related errors."""

    def __init__(self, message: str = "Scheduling failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="SCHEDULING_ERROR",
            status_code=500,
            details=details
        )


class TimeoutError(ETLPlatformException):
    """Operation timeout errors."""

    def __init__(self, message: str = "Operation timed out", details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="TIMEOUT_ERROR",
            status_code=504,
            details=details
        )
