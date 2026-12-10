import logging

from app.logging_utils import log_api_payload


def test_api_payload_logging_redacts_credentials_and_url_queries(caplog) -> None:
    logger = logging.getLogger("test.api_payload.redaction")
    logger.setLevel(logging.DEBUG)
    payload = {
        "api_key": "do-not-log-this-key",
        "url": "https://user:password@example.test/path?token=query-secret",
        "message": "Authorization: Bearer do-not-log-this-token",
    }

    with caplog.at_level(logging.DEBUG, logger=logger.name):
        log_api_payload(logger, "test request", payload)

    assert "[REDACTED]" in caplog.text
    assert "do-not-log-this-key" not in caplog.text
    assert "do-not-log-this-token" not in caplog.text
    assert "query-secret" not in caplog.text
    assert "password@" not in caplog.text


def test_api_payload_logging_truncates_large_payload(caplog) -> None:
    logger = logging.getLogger("test.api_payload.truncation")
    logger.setLevel(logging.DEBUG)

    with caplog.at_level(logging.DEBUG, logger=logger.name):
        log_api_payload(logger, "large response", {"content": "x" * 25_000})

    assert "[truncated]" in caplog.text
