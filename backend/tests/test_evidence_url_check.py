import asyncio
import ipaddress
import socket
from collections.abc import Sequence
from ipaddress import IPv4Address
from typing import Any

import httpx
import pytest

from app.evidence.models import SourceAvailability
from app.evidence.url_check import SourceAvailabilityChecker


class FakeAsyncClient:
    def __init__(self, response_status: int, **_: Any) -> None:
        self._response_status = response_status
        self.request_options: dict[str, Any] = {}

    async def __aenter__(self) -> "FakeAsyncClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def head(self, url: str, **kwargs: Any) -> Any:
        self.request_options = {"url": url, **kwargs}
        return type("Response", (), {"status_code": self._response_status})()


def fake_resolver(
    addresses: Sequence[IPv4Address],
):
    async def resolve(_: str, __: int) -> Sequence[IPv4Address]:
        return addresses

    return resolve


def test_source_checker_rejects_private_hosts_without_http_request() -> None:
    client = FakeAsyncClient(200)
    checker = SourceAvailabilityChecker(
        resolver=fake_resolver([ipaddress.ip_address("127.0.0.1")]),
        client_factory=lambda **kwargs: client,
    )

    result = asyncio.run(checker.check("http://localhost/private"))

    assert result.status == "blocked"
    assert result.reason_code == "non_public_host"
    assert client.request_options == {}


def test_source_checker_uses_head_and_does_not_follow_redirects() -> None:
    client = FakeAsyncClient(302)
    checker = SourceAvailabilityChecker(
        resolver=fake_resolver([ipaddress.ip_address("93.184.216.34")]),
        client_factory=lambda **kwargs: client,
    )

    result = asyncio.run(checker.check("https://example.com/source"))

    assert isinstance(result, SourceAvailability)
    assert result.status == "available"
    assert result.http_status == 302
    assert client.request_options["follow_redirects"] is False


def test_source_checker_reports_dns_failures_without_hiding_error_type() -> None:
    async def raise_dns_error(_: str, __: int) -> Sequence[IPv4Address]:
        raise socket.gaierror("name resolution failed")

    checker = SourceAvailabilityChecker(resolver=raise_dns_error)

    result = asyncio.run(checker.check("https://missing.example/source"))

    assert result.status == "unavailable"
    assert result.reason_code == "dns_lookup_failed"


def test_source_checker_reports_http_failures() -> None:
    class FailedClient(FakeAsyncClient):
        async def head(self, url: str, **kwargs: Any) -> Any:
            raise httpx.ConnectError("connection failed")

    checker = SourceAvailabilityChecker(
        resolver=fake_resolver([ipaddress.ip_address("93.184.216.34")]),
        client_factory=lambda **kwargs: FailedClient(200),
    )

    result = asyncio.run(checker.check("https://example.com/source"))

    assert result.status == "unavailable"
    assert result.reason_code == "request_failed"
