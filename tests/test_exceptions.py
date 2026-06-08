"""Tests for custom exceptions."""
import pytest

from gateway_multiplex.exceptions import NonRetryableError, RetryableError, CircuitOpenError


class TestExceptions:
    def test_non_retryable_error(self):
        err = NonRetryableError("bad request")
        assert str(err) == "bad request"
        with pytest.raises(NonRetryableError):
            raise err

    def test_retryable_error(self):
        err = RetryableError("timeout")
        assert str(err) == "timeout"
        with pytest.raises(RetryableError):
            raise err

    def test_circuit_open_error(self):
        err = CircuitOpenError("circuit open")
        assert str(err) == "circuit open"
        with pytest.raises(CircuitOpenError):
            raise err
