"""Public admission. Only the configured reverse proxy supplies client IPs."""

import ipaddress
import json
import os
import shutil
from tempfile import TemporaryFile
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from ..jobs.store import QUEUE_LIMIT, Problem, check, digest


def staging():
    return os.getenv("MANUPUB_PROFILE") == "staging"


def production():
    return os.getenv("MANUPUB_PROFILE") == "production"


def public():
    """Both server profiles require the bot check and request limits."""
    return staging() or production()


def configured():
    origin = urlsplit(os.getenv("MANUPUB_ORIGIN", ""))
    return (
        origin.scheme == "https"
        and origin.hostname
        and not origin.path
        and not os.getenv("MANUPUB_LOCAL_TOKEN")
        and os.getenv("MANUPUB_LOCAL_WEB") != "1"
        and os.getenv("TURNSTILE_SECRET")
        and os.getenv("TURNSTILE_SITE_KEY")
        and os.getenv("MANUPUB_PROXY")
    )


def ready(store):
    try:
        with TemporaryFile(dir=store.root):
            pass
        return bool(
            configured()
            and shutil.disk_usage(store.root).free
            >= int(os.getenv("MANUPUB_MIN_FREE", "536870912"))
            and store.db.get("mp:standard")
            and store.db.get("mp:cleanup")
            and not store.db.exists("mp:overdue")
            and store.depth() < QUEUE_LIMIT
        )
    except OSError:
        return False


def verify(value, ip, action="upload"):
    check(0 < len(value) <= 2048, 403, "challenge", "Repeat verification.")
    body = urlencode(
        {"secret": os.environ["TURNSTILE_SECRET"], "response": value, "remoteip": ip}
    ).encode()
    try:
        with urlopen(
            Request(
                "https://challenges.cloudflare.com/turnstile/v0/siteverify", data=body
            ),
            timeout=5,
        ) as r:
            result = json.loads(r.read(16384))
    except (OSError, ValueError) as exc:
        raise Problem(503, "challenge", "Verification unavailable.") from exc
    check(
        isinstance(result, dict)
        and result.get("success") is True
        and result.get("hostname") == urlsplit(os.environ["MANUPUB_ORIGIN"]).hostname
        and result.get("action") == action,
        403,
        "challenge",
        "Repeat verification.",
    )


def admit(store, request):
    check(
        configured()
        and request.client
        and request.client.host == os.getenv("MANUPUB_PROXY")
        and request.headers.get("host")
        == urlsplit(os.environ["MANUPUB_ORIGIN"]).netloc,
        403,
        "proxy",
        "Invalid gateway.",
    )
    # Production sits behind Cloudflare, which overwrites this header. The web
    # server must accept traffic from Cloudflare only.
    header = "cf-connecting-ip" if production() else "x-manupub-ip"
    try:
        ip = str(ipaddress.ip_address(request.headers.get(header, "")))
    except ValueError as exc:
        raise Problem(403, "proxy", "Invalid gateway.") from exc
    route = request.url.path.split("/")[2]
    if route == "jobs" and request.method == "POST":
        route = request.url.path.split("/")[-1]
    elif route == "contact" and request.method != "POST":
        route = "general"
    budgets = {
        "upload": 6,
        "cover": 10,
        "convert": 12,
        "analyze": 8,
        "retry": 6,
        "ticket": 30,
        "download": 30,
        "preview": 60,
        "contact": 4,
    }
    bucket = route if route in budgets else "general"
    limit = budgets.get(bucket, 240)
    session = request.cookies.get("mp_csrf", "")
    for kind, identity, ceiling in [("ip", ip, 2 * limit), ("session", session, limit)]:
        if not identity:
            continue
        key = f"mp:rate:{kind}:{bucket}:" + digest(identity.encode())
        with store.db.pipeline() as p:
            count, _ = p.incr(key).expire(key, 60, nx=True).execute()
        check(
            count <= ceiling, 429, "rate", "Too many requests. Try again in a minute."
        )
    if route in ("upload", "convert", "retry", "analyze"):
        check(
            ready(store), 503, "capacity", "Conversion service temporarily unavailable."
        )
    return ip
