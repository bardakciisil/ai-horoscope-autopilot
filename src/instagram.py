"""Instagram Graph API: image posts and Reels (container -> status -> publish), plus long-lived token refresh."""
import time
from datetime import datetime, timezone

import requests
from google.cloud import secretmanager

from . import config, state


def _token() -> str:
    return config.env("IG_ACCESS_TOKEN")


def _base() -> str:
    # Tokens from "Instagram API with Instagram Login" start with IG; Facebook Login tokens start with EA.
    host = "graph.instagram.com" if _token().startswith("IG") else "graph.facebook.com"
    return f"https://{host}/{config.GRAPH_VERSION}"


def _call(method: str, path: str, **params) -> dict:
    params["access_token"] = _token()
    r = requests.request(method, f"{_base()}/{path}", params=params, timeout=60)
    data = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in data:
        err = data.get("error", {})
        raise RuntimeError(f"Instagram API {path}: {err.get('message', r.text)[:300]}")
    return data


def _user() -> str:
    return config.env("IG_USER_ID")


def whoami() -> dict:
    return _call("GET", _user(), fields="id,username")


def create_image_container(image_url: str, caption: str) -> str:
    return _call("POST", f"{_user()}/media", image_url=image_url, caption=caption)["id"]


def create_reel_container(video_url: str, caption: str, thumb_offset_ms: int = 1500) -> str:
    return _call(
        "POST", f"{_user()}/media", media_type="REELS", video_url=video_url, caption=caption,
        share_to_feed="true", thumb_offset=str(thumb_offset_ms),
    )["id"]


def wait_until_ready(container_id: str, timeout_s: int = 900, every_s: int = 10) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        data = _call("GET", container_id, fields="status_code,status")
        code = data.get("status_code")
        if code in ("FINISHED", "PUBLISHED"):
            return
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram could not process the media: {data.get('status')}")
        time.sleep(every_s)
    raise TimeoutError("Instagram processing did not finish in time")


def publish(container_id: str) -> tuple[str, str]:
    media_id = _call("POST", f"{_user()}/media_publish", creation_id=container_id)["id"]
    permalink = _call("GET", media_id, fields="permalink").get("permalink", "")
    return media_id, permalink


def refresh_token_if_needed(min_days_between: int = 7) -> bool:
    """Instagram-Login long-lived tokens last 60 days; refreshing extends them. Stores the new one in Secret Manager."""
    if not _token().startswith("IG"):
        return False  # Facebook-Login Page tokens do not expire.
    meta = state.get_meta("ig_token")
    last = meta.get("refreshed_at")
    now = datetime.now(timezone.utc)
    if last and (now - last).days < min_days_between:
        return False
    r = requests.get(
        "https://graph.instagram.com/refresh_access_token",
        params={"grant_type": "ig_refresh_token", "access_token": _token()}, timeout=60,
    )
    data = r.json()
    if "access_token" not in data:
        raise RuntimeError(f"Token refresh failed: {data.get('error', data)}")
    sm = secretmanager.SecretManagerServiceClient()
    parent = sm.secret_path(config.PROJECT_ID, config.SECRET_IG_TOKEN)
    sm.add_secret_version(parent=parent, payload={"data": data["access_token"].encode()})
    state.set_meta("ig_token", refreshed_at=now, expires_in_days=int(data.get("expires_in", 0)) // 86400)
    return True
