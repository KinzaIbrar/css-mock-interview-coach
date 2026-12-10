"""Trusted-hop-aware client IP extraction, for the IP half of login throttling only.

`request.client.host` is the TCP peer, which behind Render's edge proxy is the proxy itself -- using it
directly for IP-scoped throttling would throttle every user behind that one address instead of any real
attacker. `X-Forwarded-For` carries the real chain ("client, proxy1, proxy2, ..."), but every entry an
attacker's own request supplies is self-reported and untrustworthy; only entries appended by proxies we
actually trust are reliable. With `settings.trusted_proxy_count` trusted hops directly in front of this
app, the genuine client IP is the Nth-from-the-right entry -- everything to its left (including a
client-supplied fake prefix) is ignored.
"""

from fastapi import Request

from app.core.config import settings


def get_client_ip(request: Request) -> str:
    n = settings.trusted_proxy_count
    if n > 0:
        xff = request.headers.get("x-forwarded-for", "")
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if len(parts) >= n:
            return parts[-n]
    return request.client.host if request.client else "unknown"
