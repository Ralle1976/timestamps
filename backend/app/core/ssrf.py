"""Shared SSRF / public-target validation for outbound HTTP(S) and NTP targets."""
from __future__ import annotations

import ipaddress
import re
import socket
from typing import Any, Callable, List, Tuple
from urllib.parse import urlparse

HOSTNAME_RE = re.compile(
    r"^(?=.{3,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$"
)
BLOCKED_HOST_SUFFIXES = (".local", ".internal", ".localhost", ".lan", ".home", ".arpa")
BLOCKED_WILDCARD_DNS_DOMAINS = (
    "localtest.me",
    "lvh.me",
    "nip.io",
    "sslip.io",
    "xip.io",
    "traefik.me",
)


class SSRFValidationError(ValueError):
    """Raised when an outbound target URL/host violates SSRF public-target policy."""


def is_public_ip(ip_str: str) -> bool:
    """True only for globally routable public IP addresses."""
    clean = ip_str.strip().split("%", 1)[0]
    if not clean:
        return False
    ip = ipaddress.ip_address(clean)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return (
        ip.is_global
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_multicast
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def validate_public_hostname(raw_host: str) -> str:
    """Validate and normalize a public DNS hostname (no IP literals or local suffixes)."""
    host = (raw_host or "").strip().lower().rstrip(".")
    if not host or any(ord(c) < 32 or ord(c) == 127 or c.isspace() for c in host):
        raise SSRFValidationError("Ungültiger Hostname.")
    try:
        ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        pass
    else:
        raise SSRFValidationError(f"IP-Literale sind nicht zulässig: {host}")
    if host == "localhost" or any(host.endswith(suffix) for suffix in BLOCKED_HOST_SUFFIXES):
        raise SSRFValidationError(
            f"Lokaler oder reservierter Hostname nicht zulässig: {host}"
        )
    if not HOSTNAME_RE.match(host):
        raise SSRFValidationError(f"Ungültiger Hostname '{host}'.")
    return host


def is_wildcard_dns_domain(host: str) -> bool:
    """True for known wildcard/loopback DNS services commonly abused for SSRF."""
    norm = host.strip().lower().rstrip(".")
    return any(
        norm == domain or norm.endswith("." + domain)
        for domain in BLOCKED_WILDCARD_DNS_DOMAINS
    )


def resolve_public_targets(
    host: str,
    port: int,
    *,
    socktype: int = 0,
    getaddrinfo_fn: Callable[..., Any] = socket.getaddrinfo,
) -> List[Tuple[int, str]]:
    """Resolve hostname via DNS and reject any non-public target IP."""
    infos = getaddrinfo_fn(host, port, type=socktype)
    ipv4_targets: List[Tuple[int, str]] = []
    ipv6_targets: List[Tuple[int, str]] = []
    seen: set[Tuple[int, str]] = set()
    for family, _, _, _, sockaddr in infos:
        if family not in (socket.AF_INET, socket.AF_INET6) or not sockaddr:
            continue
        ip_raw = str(sockaddr[0]).split("%", 1)[0]
        if not is_public_ip(ip_raw):
            raise SSRFValidationError(
                f"Hostname '{host}' löst auf eine nicht-öffentliche Adresse auf: {ip_raw}"
            )
        target = (family, ip_raw)
        if target in seen:
            continue
        seen.add(target)
        if family == socket.AF_INET:
            ipv4_targets.append(target)
        else:
            ipv6_targets.append(target)
    targets = ipv4_targets + ipv6_targets
    if not targets:
        raise SSRFValidationError(
            f"Hostname '{host}' lieferte keine gültige Zieladresse."
        )
    return targets


def validate_public_https_url(
    raw_url: str,
    *,
    resolve_dns: bool = True,
    allow_unresolvable_dns: bool = False,
    getaddrinfo_fn: Callable[..., Any] = socket.getaddrinfo,
) -> str:
    """Validate an outbound HTTPS URL (e.g. Web-Push endpoint) against SSRF."""
    url = (raw_url or "").strip()
    if not url or any(ord(c) < 32 or ord(c) == 127 or c.isspace() for c in url):
        raise SSRFValidationError("Ungültige Push-Endpunkt-URL.")
    if "\\" in url.split("?", 1)[0]:
        raise SSRFValidationError("Ungültige Zeichen in Push-Endpunkt-URL.")

    parsed = urlparse(url)
    if parsed.scheme.lower() != "https":
        raise SSRFValidationError("Nur HTTPS-Push-Endpunkte sind zulässig.")
    if parsed.username is not None or parsed.password is not None:
        raise SSRFValidationError("Benutzerdaten in Push-Endpunkt-URL sind nicht zulässig.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise SSRFValidationError("Ungültiger Port in Push-Endpunkt-URL.") from exc
    if port is not None and port != 443:
        raise SSRFValidationError("Nur Standard-HTTPS-Port 443 ist zulässig.")

    host = validate_public_hostname(parsed.hostname or "")
    if is_wildcard_dns_domain(host):
        raise SSRFValidationError(
            f"Wildcard-/Loopback-DNS-Hostname nicht zulässig: {host}"
        )

    if resolve_dns:
        try:
            resolve_public_targets(
                host,
                443,
                socktype=socket.SOCK_STREAM,
                getaddrinfo_fn=getaddrinfo_fn,
            )
        except socket.gaierror as exc:
            if not allow_unresolvable_dns:
                raise SSRFValidationError(
                    f"Push-Endpunkt '{host}' konnte nicht aufgelöst werden."
                ) from exc

    return url
