import asyncio
import ipaddress
import socket
from collections.abc import Awaitable, Callable, Sequence
from datetime import datetime, timezone
from ipaddress import IPv4Address, IPv6Address
from typing import Any

import httpx
from pydantic import AnyHttpUrl, TypeAdapter

from app.evidence.models import SourceAvailability
from app.logging_config import get_logger
from app.logging_utils import log_api_payload

IP = IPv4Address | IPv6Address
AddressResolver = Callable[[str, int], Awaitable[Sequence[IP]]]
HTTPClientFactory = Callable[..., Any]
_HTTP_URL_ADAPTER = TypeAdapter(AnyHttpUrl)
logger = get_logger(__name__)


async def _resolve_host_addresses(host: str, port: int) -> Sequence[IP]:
    literal_address = _parse_ip_address(host)
    if literal_address is not None:
        return [literal_address]

    results = await asyncio.to_thread(
        socket.getaddrinfo,
        host,
        port,
        socket.AF_UNSPEC,
        socket.SOCK_STREAM,
    )
    return list(
        {
            ipaddress.ip_address(result[4][0])
            for result in results
        }
    )


def _parse_ip_address(host: str) -> IP | None:
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        return None


class SourceAvailabilityChecker:
    def __init__(
        self,
        *,
        timeout_seconds: float = 5,
        resolver: AddressResolver = _resolve_host_addresses,
        client_factory: HTTPClientFactory = httpx.AsyncClient,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive.")
        self._timeout_seconds = timeout_seconds
        self._resolver = resolver
        self._client_factory = client_factory

    async def check(self, source_url: AnyHttpUrl | str) -> SourceAvailability:
        validated_url = _HTTP_URL_ADAPTER.validate_python(source_url)
        checked_at = datetime.now(timezone.utc)
        host = validated_url.host
        port = validated_url.port or (443 if validated_url.scheme == "https" else 80)

        try:
            addresses = await self._resolver(host, port)
        except socket.gaierror:
            logger.warning("Evidence source availability check failed reason=dns")
            return SourceAvailability(
                status="unavailable",
                checked_at=checked_at,
                reason_code="dns_lookup_failed",
            )

        if not addresses:
            logger.warning(
                "Evidence source availability check failed reason=no_addresses"
            )
            return SourceAvailability(
                status="unavailable",
                checked_at=checked_at,
                reason_code="dns_no_addresses",
            )
        if any(not address.is_global for address in addresses):
            logger.warning(
                "Evidence source availability check blocked reason=non_public_host"
            )
            return SourceAvailability(
                status="blocked",
                checked_at=checked_at,
                reason_code="non_public_host",
            )

        try:
            log_api_payload(
                logger,
                "Evidence source availability request",
                {"method": "HEAD", "url": str(validated_url)},
            )
            async with self._client_factory(
                timeout=self._timeout_seconds,
                follow_redirects=False,
                trust_env=False,
            ) as client:
                response = await client.head(
                    str(validated_url),
                    follow_redirects=False,
                )
        except httpx.TimeoutException:
            logger.warning(
                "Evidence source availability check failed reason=timeout"
            )
            return SourceAvailability(
                status="unavailable",
                checked_at=checked_at,
                reason_code="request_timeout",
            )
        except httpx.RequestError:
            logger.warning(
                "Evidence source availability check failed reason=request_error"
            )
            return SourceAvailability(
                status="unavailable",
                checked_at=checked_at,
                reason_code="request_failed",
            )

        status_code = response.status_code
        log_api_payload(
            logger,
            "Evidence source availability response",
            {"status_code": status_code},
        )
        if status_code < 400:
            status = "available"
            reason_code = "http_response"
        elif status_code in {401, 403, 405}:
            status = "unknown"
            reason_code = "head_not_accessible"
        else:
            status = "unavailable"
            reason_code = "http_error"
        if status != "available":
            logger.info(
                "Evidence source availability check completed status=%s "
                "reason=%s http_status=%d",
                status,
                reason_code,
                status_code,
            )
        return SourceAvailability(
            status=status,
            checked_at=checked_at,
            http_status=status_code,
            reason_code=reason_code,
        )
