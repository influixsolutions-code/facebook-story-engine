"""Publishing to a Facebook Page through the Graph API.

Your content, on your Page, with a token you give it in Settings.
Nothing leaves this app unless you press the Publish button.

You need two things, once:
  1. Your Page ID     - your Page -> About -> Page transparency -> Page ID
  2. A Page access token with the `pages_manage_posts` permission
     (developers.facebook.com -> Graph API Explorer -> pick the Page -> Generate)
Put them in Settings (saved on your computer, in ~/.story-engine/config.json)
or in the FB_PAGE_ID and FB_PAGE_TOKEN environment variables.
"""

from __future__ import annotations

import base64
import binascii
import re

import requests

GRAPH = "https://graph.facebook.com/v21.0"
TIMEOUT = 120


class FacebookError(RuntimeError):
    """The Graph API refused the request. The message is Facebook's own."""


def _fail(resp: requests.Response) -> None:
    """Raise with Facebook's real message, not a bare status code."""
    try:
        err = resp.json().get("error", {})
        msg = err.get("message") or resp.text
        kind = err.get("type")
        code = err.get("code")
        detail = f"{msg}" + (f" [{kind} {code}]" if kind else "")
    except ValueError:
        detail = resp.text or f"HTTP {resp.status_code}"
    raise FacebookError(detail)


def parse_data_url(data_url: str) -> tuple[bytes, str]:
    """Split a data: URL into (bytes, extension). Plain base64 works too."""
    if not data_url:
        raise FacebookError("There is no image to post.")

    match = re.match(r"^data:image/(?P<ext>[a-zA-Z0-9.+-]+);base64,(?P<b64>.+)$", data_url, re.S)
    payload = match.group("b64") if match else data_url
    ext = (match.group("ext") if match else "png").lower()
    if ext == "jpeg":
        ext = "jpg"

    try:
        return base64.b64decode(payload, validate=True), ext
    except (binascii.Error, ValueError) as exc:
        raise FacebookError(f"The image is not valid base64: {exc}") from exc


def check_token(page_id: str, token: str) -> dict:
    """Confirm the token really opens this Page before anything is posted."""
    if not page_id or not token:
        raise FacebookError("Add your Page ID and Page token in Settings first.")

    resp = requests.get(
        f"{GRAPH}/{page_id}",
        params={"fields": "id,name", "access_token": token},
        timeout=TIMEOUT,
    )
    if not resp.ok:
        _fail(resp)
    return resp.json()


def publish_photo(*, page_id: str, token: str, image_bytes: bytes, ext: str, caption: str) -> dict:
    """Upload the image to the Page with the story as its caption."""
    resp = requests.post(
        f"{GRAPH}/{page_id}/photos",
        data={"caption": caption or "", "published": "true", "access_token": token},
        files={"source": (f"story.{ext}", image_bytes, f"image/{ext}")},
        timeout=TIMEOUT,
    )
    if not resp.ok:
        _fail(resp)
    return resp.json()


def publish_photo_url(*, page_id: str, token: str, url: str, caption: str) -> dict:
    """Same as publish_photo, when the image lives at a public URL."""
    resp = requests.post(
        f"{GRAPH}/{page_id}/photos",
        data={"url": url, "caption": caption or "", "published": "true", "access_token": token},
        timeout=TIMEOUT,
    )
    if not resp.ok:
        _fail(resp)
    return resp.json()


def publish_text(*, page_id: str, token: str, message: str) -> dict:
    """Text-only post, for a story that goes out without an image."""
    if not (message or "").strip():
        raise FacebookError("The post is empty.")

    resp = requests.post(
        f"{GRAPH}/{page_id}/feed",
        data={"message": message, "access_token": token},
        timeout=TIMEOUT,
    )
    if not resp.ok:
        _fail(resp)
    return resp.json()


def post_url(page_id: str, result: dict) -> str:
    """Link to the new post, so you can open it straight away."""
    post_id = result.get("post_id") or result.get("id") or ""
    if "_" in post_id:
        return f"https://www.facebook.com/{post_id.replace('_', '/posts/')}"
    return f"https://www.facebook.com/{page_id}"
