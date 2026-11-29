"""Input hygiene for a public demo: URL checks (no SSRF), IP hashing and rate limiting."""

from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import socket
import time
from collections import defaultdict, deque
from urllib.parse import urlparse, urlunparse

from .config import settings


class UnsafeUrl(ValueError):
    pass


def normalize_website(raw: str) -> str:
    """'bakkerij-jansen.nl' -> 'https://bakkerij-jansen.nl/'. Raises UnsafeUrl on nonsense."""
    raw = (raw or "").strip()
    if not raw:
        raise UnsafeUrl("Vul het adres van je website in.")
    if "://" not in raw:
        raw = "https://" + raw
    p = urlparse(raw)
    if p.scheme not in ("http", "https"):
        raise UnsafeUrl("Alleen http(s)-adressen zijn toegestaan.")
    host = (p.hostname or "").lower().rstrip(".")
    if not host or "." not in host or len(host) > 253:
        raise UnsafeUrl("Dat lijkt geen geldig website-adres.")
    if p.port not in (None, 80, 443):
        raise UnsafeUrl("Alleen standaardpoorten (80/443) zijn toegestaan.")
    if p.username or p.password:
        raise UnsafeUrl("Adressen met inloggegevens zijn niet toegestaan.")
    try:  # a bare IP is never a company website
        ipaddress.ip_address(host.strip("[]"))
        is_ip = True
    except ValueError:
        is_ip = False
    if is_ip:
        raise UnsafeUrl("Gebruik de domeinnaam van je website, geen IP-adres.")
    if host in ("localhost",) or host.endswith((".local", ".internal", ".lan", ".localhost")):
        raise UnsafeUrl("Dat adres is niet publiek bereikbaar.")
    return urlunparse((p.scheme, host, p.path or "/", "", p.query, ""))


def _is_public_ip(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    return not (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
        or (addr.version == 6 and addr.ipv4_mapped is not None and not _is_public_ip(str(addr.ipv4_mapped)))
    )


async def assert_public_host(url: str) -> None:
    """Resolve the host and refuse anything that points into a private network (SSRF guard)."""
    host = urlparse(url).hostname or ""
    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror as e:
        raise UnsafeUrl(f"Kan {host} niet vinden. Klopt het adres?") from e
    ips = {info[4][0] for info in infos}
    if not ips or not all(_is_public_ip(ip) for ip in ips):
        raise UnsafeUrl("Dat adres is niet publiek bereikbaar.")


def hash_ip(ip: str) -> str:
    return hashlib.sha256(f"{settings.ip_salt}:{ip}".encode()).hexdigest()[:24]


class RateLimiter:
    """Sliding window per key. In-process is fine: the agent runs as one process."""

    def __init__(self, limit: int, window_s: int = 3600):
        self.limit = limit
        self.window_s = window_s
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        q = self._hits[key]
        while q and now - q[0] > self.window_s:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True


run_limiter = RateLimiter(settings.runs_per_ip_per_hour)
lead_limiter = RateLimiter(10)
