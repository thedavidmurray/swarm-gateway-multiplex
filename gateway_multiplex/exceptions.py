"""Custom exceptions for the gateway multiplexer."""


class NonRetryableError(Exception):
    """Error that should not be retried (e.g., 400 Bad Request, invalid payload)."""


class RetryableError(Exception):
    """Error that may be retried (e.g., 500 Internal Server Error, timeout)."""


class CircuitOpenError(Exception):
    """Raised when a circuit breaker is open for a channel."""
