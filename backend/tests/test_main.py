import asyncio
import logging

from fastapi import Request
from fastapi.testclient import TestClient

from app.main import app, unexpected_error_handler


client = TestClient(app)


def test_health_returns_service_status() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "SENTINEL AI API"}


def test_cors_allows_local_frontend_origin() -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_unexpected_error_response_is_sanitized_and_logged(caplog) -> None:
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/test",
            "headers": [],
            "query_string": b"token=unused",
        }
    )
    sensitive_detail = "private-exception-detail"
    try:
        raise RuntimeError(sensitive_detail)
    except RuntimeError as exc:
        with caplog.at_level(logging.ERROR):
            response = asyncio.run(unexpected_error_handler(request, exc))

    assert response.status_code == 500
    assert response.body == (
        b'{"code":"internal_error","detail":"An unexpected error occurred."}'
    )
    assert "Unhandled API exception" in caplog.text
    assert sensitive_detail not in caplog.text
