"""
SSRF guard for URLs derived from external API response bodies.

This module provides a pragmatic defence-in-depth check: resolve the
hostname to IP addresses and reject any that fall in private/loopback/
link-local/reserved/multicast ranges before the actual HTTP request is
made.

IMPORTANT — known limitation: this is NOT a complete SSRF prevention
mechanism.  It does NOT fully prevent DNS-rebinding TOCTOU attacks (the
name could resolve to a safe IP here but be swapped to a private one
before the actual TCP connection is made).  It is intended as a
best-effort guard that raises the cost of exploitation.  For stronger
guarantees, use a dedicated egress proxy or sandbox with network-level
controls.
"""

import ipaddress
import socket
from urllib.parse import urlparse


def assert_safe_download_url(url: str) -> None:
    """Raise ValueError if *url* looks like it could be an SSRF target.

    Checks performed:
    - Scheme must be ``http`` or ``https``.
    - The hostname must be resolvable.
    - None of the resolved IP addresses may be private, loopback,
      link-local, reserved, multicast, or the unspecified address
      (0.0.0.0 / ::/0).

    This is a pragmatic guard and does NOT fully prevent DNS-rebinding
    TOCTOU attacks.  Apply this immediately before calling
    ``requests.get`` / ``_download_to`` with a URL extracted from an
    external API response body.

    Args:
        url: The URL to validate.

    Raises:
        ValueError: If the URL fails any check.
    """
    parsed = urlparse(url)

    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise ValueError(
            f"assert_safe_download_url: rejected URL with scheme {scheme!r} "
            f"(only http/https allowed): {url!r}"
        )

    host = parsed.hostname
    if not host:
        raise ValueError(
            f"assert_safe_download_url: URL has no hostname: {url!r}"
        )

    try:
        results = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError(
            f"assert_safe_download_url: failed to resolve hostname {host!r}: {exc}"
        ) from exc

    for _family, _type, _proto, _canonname, sockaddr in results:
        raw_ip = sockaddr[0]
        try:
            addr = ipaddress.ip_address(raw_ip)
        except ValueError:
            # Should not happen with well-formed getaddrinfo output, but be safe.
            continue

        if (
            addr.is_private
            or addr.is_loopback
            or addr.is_link_local
            or addr.is_reserved
            or addr.is_multicast
            or addr.is_unspecified
        ):
            raise ValueError(
                f"assert_safe_download_url: hostname {host!r} resolves to "
                f"a non-routable/internal address {raw_ip!r} — request blocked "
                f"to prevent SSRF. URL: {url!r}"
            )
