"""Unit tests for functional Redis readiness validation."""

from unittest.mock import Mock, patch

import pytest

from app.services.readiness import check_redis


@pytest.mark.unit
def test_check_redis_ping_write_read_delete_succeeds():
    redis_mock = Mock()
    redis_mock.ping.return_value = True
    redis_mock.set.return_value = True
    redis_mock.get.side_effect = lambda key: redis_mock.set.call_args.args[1]
    redis_mock.delete.return_value = 1

    with patch("app.services.readiness.redis_client", redis_mock):
        result = check_redis()

    assert result["status"] == "healthy"
    assert result["latency_ms"] >= 0
    redis_mock.ping.assert_called_once_with()
    redis_mock.set.assert_called_once()
    key, value = redis_mock.set.call_args.args
    assert key.startswith("portal-os:readiness:")
    assert redis_mock.set.call_args.kwargs == {"ex": 30}
    redis_mock.get.assert_called_once_with(key)
    redis_mock.delete.assert_called_once_with(key)


@pytest.mark.unit
def test_check_redis_unavailable_returns_failure_and_latency():
    redis_mock = Mock()
    redis_mock.ping.side_effect = ConnectionError("Redis unavailable")

    with patch("app.services.readiness.redis_client", redis_mock):
        result = check_redis()

    assert result["status"] == "unhealthy"
    assert result["error"] == "Redis unavailable"
    assert result["latency_ms"] >= 0
    redis_mock.set.assert_not_called()
    redis_mock.get.assert_not_called()
    redis_mock.delete.assert_not_called()


@pytest.mark.unit
@pytest.mark.parametrize(
    ("operation", "exception", "error_text"),
    [
        ("set", RuntimeError("write failed"), "write failed"),
        ("get", RuntimeError("read failed"), "read failed"),
    ],
)
def test_check_redis_write_or_read_failure_is_reported_and_key_cleaned(
    operation, exception, error_text
):
    redis_mock = Mock()
    redis_mock.ping.return_value = True
    redis_mock.set.return_value = True
    redis_mock.get.return_value = "test-value"
    redis_mock.delete.return_value = 1
    getattr(redis_mock, operation).side_effect = exception

    with patch("app.services.readiness.redis_client", redis_mock):
        result = check_redis()

    assert result["status"] == "unhealthy"
    assert error_text in result["error"]
    assert result["latency_ms"] >= 0

    if operation == "set":
        redis_mock.get.assert_not_called()
        redis_mock.delete.assert_not_called()
    else:
        redis_mock.delete.assert_called_once_with(redis_mock.set.call_args.args[0])


@pytest.mark.unit
def test_check_redis_unexpected_value_fails_and_deletes_key():
    redis_mock = Mock()
    redis_mock.ping.return_value = True
    redis_mock.set.return_value = True
    redis_mock.get.return_value = "wrong-value"
    redis_mock.delete.return_value = 1

    with patch("app.services.readiness.redis_client", redis_mock):
        result = check_redis()

    assert result["status"] == "unhealthy"
    assert "unexpected value" in result["error"]
    redis_mock.delete.assert_called_once_with(redis_mock.set.call_args.args[0])
