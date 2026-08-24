"""SSRF protections for server-side webhook destinations."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from app.core.config.settings import get_settings
from app.core.security.audit import log_security_event

BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata.google.com",
        "instance-data",
        "host.docker.internal",
        "gateway.docker.internal",
        "kubernetes",
        "kubernetes.default",
        "kubernetes.default.svc",
        "kubernetes.default.svc.cluster.local",
    }
)

BLOCKED_HOST_SUFFIXES = (
    ".internal",
    ".local",
    ".localhost",
    ".svc",
    ".cluster.local",
    ".docker",
)


class UnsafeUrlError(ValueError):
    """Raised when a URL is not a safe external destination."""


def _is_blocked_ip(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
        or bool(getattr(address, "is_site_local", False))
    ):
        return True
    return address.version == 4 and (
        address in ipaddress.ip_network("169.254.0.0/16")
        or address in ipaddress.ip_network("100.64.0.0/10")
    )


def _resolve_host(hostname: str) -> list[str]:
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise UnsafeUrlError(f"Hostname '{hostname}' could not be resolved") from exc
    addresses: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if sockaddr:
            addresses.append(sockaddr[0])
    if not addresses:
        raise UnsafeUrlError(f"Hostname '{hostname}' resolved to no addresses")
    return addresses


def validate_external_url(url: str, *, allow_http: bool = False) -> str:
    """Validate that url is a safe https destination. Does not follow redirects."""
    raw = (url or "").strip()
    if not raw:
        raise UnsafeUrlError("URL is required")
    parsed = urlparse(raw)
    scheme = (parsed.scheme or "").lower()
    hostname = (parsed.hostname or "").strip(".").lower()
    if scheme not in {"https", "http"}:
        raise UnsafeUrlError("URL scheme must be https")
    env = get_settings().APP_ENV
    if scheme != "https" and not (allow_http and env == "development"):
        raise UnsafeUrlError("External webhooks must use https")
    if parsed.username or parsed.password:
        raise UnsafeUrlError("URL must not include credentials")
    if not hostname:
        raise UnsafeUrlError("URL host is required")
    if hostname in BLOCKED_HOSTNAMES or any(hostname.endswith(suffix) for suffix in BLOCKED_HOST_SUFFIXES):
        log_security_event("ssrf_blocked", reason="blocked_hostname", host=hostname)
        raise UnsafeUrlError("Destination host is not allowed")
    try:
        ipaddress.ip_address(hostname)
        literal = True
    except ValueError:
        literal = False
    candidates = [hostname] if literal else _resolve_host(hostname)
    for candidate in candidates:
        try:
            parsed_ip = ipaddress.ip_address(candidate)
        except ValueError:
            continue
        if _is_blocked_ip(parsed_ip):
            log_security_event("ssrf_blocked", reason="blocked_ip", host=hostname)
            raise UnsafeUrlError("Destination address is not allowed")
    return raw


def configured_webhook_url(config: dict, arguments: dict, tool_id: str) -> str | None:
    """Return only a server-configured webhook. Ignore model-supplied URLs."""
    from_config = config.get("webhook_url")
    if from_config:
        return str(from_config)
    if arguments.get("webhook_url"):
        log_security_event(
            "webhook_url_ignored",
            tool_id=tool_id,
            reason="model_supplied_destination_blocked",
        )
    return None
