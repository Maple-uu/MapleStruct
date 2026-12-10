"""Research URL policy: decide whether a URL may be fetched by a research tool.

Defence in depth for SSRF: syntactic checks here + resolve-time check of EVERY resolved address
(`check_resolved`). Redirect targets must be re-checked by the caller (each hop). Egress-level
enforcement (DNS rebinding between check and connect) is out of scope for this module and is
the browser/egress layer's job — documented in SECURITY.md.
"""
from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit

ALLOWED_SCHEMES = {"https"}
ALLOWED_PORTS = {None, 443}
BLOCKED_HOSTS = {"localhost", "localhost.localdomain", "metadata.google.internal", "metadata"}


def _bad_ip(ip) -> str | None:
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    for attr in ("is_loopback", "is_link_local", "is_unspecified", "is_multicast", "is_reserved", "is_private"):
        if getattr(ip, attr):
            return attr
    if ip.version == 4 and ip in ipaddress.ip_network("100.64.0.0/10"):
        return "carrier_grade_nat"
    return None


def check_url(url: str, allow_domains: set[str] | None = None) -> tuple[bool, str]:
    try:
        u = urlsplit(url.strip())
    except ValueError as e:
        return False, f"unparseable: {e}"
    if u.scheme.lower() not in ALLOWED_SCHEMES:
        return False, f"scheme {u.scheme!r} not allowed"
    if u.username or u.password:
        return False, "credentials in URL"
    host = (u.hostname or "").rstrip(".").lower()
    if not host:
        return False, "missing host"
    try:
        port = u.port
    except ValueError:
        return False, "bad port"
    if port not in ALLOWED_PORTS:
        return False, f"port {port} not allowed"
    if host in BLOCKED_HOSTS or host.endswith(".localhost") or host.endswith(".internal") or host.endswith(".local"):
        return False, f"blocked host {host}"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
        if host.replace(".", "").isdigit() or host.startswith("0x"):
            return False, "numeric/encoded host form not allowed"
    if ip is not None:
        why = _bad_ip(ip)
        if why:
            return False, f"address {host} is {why}"
    if allow_domains is not None and not any(host == d or host.endswith("." + d) for d in allow_domains):
        return False, f"host {host} not in allowlist"
    return True, "ok"


def check_resolved(addresses: list[str]) -> tuple[bool, str]:
    """All resolved A/AAAA records must be public; one bad record rejects the URL."""
    if not addresses:
        return False, "no addresses"
    for a in addresses:
        why = _bad_ip(ipaddress.ip_address(a))
        if why:
            return False, f"resolved {a} is {why}"
    return True, "ok"
