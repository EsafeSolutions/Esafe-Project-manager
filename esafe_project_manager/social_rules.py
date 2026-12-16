"""Pure validation for client integrations. No provider calls or credentials."""
import hashlib
import hmac
import ipaddress
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

PLATFORMS = {"Facebook": "Meta", "Instagram": "Meta", "WhatsApp": "Meta",
             "TikTok": "TikTok", "Google Business": "Google", "Website": "Google"}


def public_url(value, domains=None):
    parsed = urlparse(str(value or ""))
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError("Use an HTTPS URL without credentials or a custom port.")
    if host == "localhost" or host.endswith((".local", ".internal", ".localhost")) or "." not in host:
        raise ValueError("Use a public website or media URL.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None:
        raise ValueError("Use a public hostname, not an IP address.")
    if domains is not None and host not in {d.strip().lower() for d in domains.split(",") if d.strip()}:
        raise ValueError("Ask an administrator to allow this media hostname in the provider settings.")
    return value


def identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,200}", str(value or "")):
        raise ValueError("Invalid provider resource identifier.")
    return value


def webhook_signature(body, signature, secret):
    if not secret or not isinstance(signature, str):
        return False
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)


def thread_key(connection, contact):
    return hashlib.sha256((connection + ":" + contact).encode()).hexdigest()


def utc_datetime(value):
    date = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return date.replace(tzinfo=timezone.utc) if date.tzinfo is None else date.astimezone(timezone.utc)


def reply_window(last_inbound, now=None):
    if not last_inbound:
        return False
    now = utc_datetime(now or datetime.now(timezone.utc))
    delta = now - utc_datetime(last_inbound)
    return timedelta(0) <= delta < timedelta(hours=24)


def validate_post(platform, post, media_domains="", options=None):
    options = options or {}
    caption = (post.get("caption") or "").strip()
    media = post.get("asset_url") or ""
    if not caption:
        raise ValueError("Add a caption before scheduling API publishing.")
    limits = {"Facebook": 63206, "Instagram": 2200, "TikTok": 2200, "Google Business": 1500}
    if platform not in limits:
        raise ValueError("This channel does not support social post publishing here.")
    if len(caption) > limits[platform]:
        raise ValueError("The caption exceeds this platform's supported limit.")
    if platform in ("Instagram", "TikTok") and not media:
        raise ValueError("Add a direct public media URL, not a folder link.")
    if media:
        public_url(media, media_domains)
    if platform == "TikTok":
        if options.get("consent") is not True:
            raise ValueError("Explicitly approve sending this video to TikTok.")
        if options.get("mode") == "draft":
            return {"caption": caption, "asset_url": media, "options": options}
        if not options.get("privacy_level"):
            raise ValueError("Choose TikTok visibility and explicitly approve sending this video.")
        if options.get("privacy_level") not in {"PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "SELF_ONLY"}:
            raise ValueError("Choose a supported TikTok visibility.")
    return {"caption": caption, "asset_url": media, "options": options}
