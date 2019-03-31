"""DeArrow — community-submitted alternative titles & thumbnails.

DeArrow lives next door to SponsorBlock at sponsor.ajay.app. Users submit
non-clickbait alternate titles and thumbnail timestamps for videos; the API
returns the highest-rated submissions plus original-title/thumbnail context.

Useful as an "alternative presentation" channel for any UI that wants to
show a less-clickbait surface for a video.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from backend.jobs.store import job_dir, write_json


ENDPOINT = "https://sponsor.ajay.app/api/branding"
TIMEOUT_SECONDS = 5


def fetch_dearrow(job_id: str, video_id: str | None) -> dict[str, Any] | None:
    if not video_id:
        return None
    url = f"{ENDPOINT}?{urllib.parse.urlencode({'videoID': video_id, 'returnUserID': 'false'})}"
    request = urllib.request.Request(url, headers={
        "User-Agent": "Goldenboy/1.0",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            raw = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return _empty(video_id, reason="no_submissions")
        return _empty(video_id, reason=f"http_{exc.code}")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return _empty(video_id, reason=f"network_error:{type(exc).__name__}")

    try:
        body = json.loads(raw)
    except json.JSONDecodeError:
        return _empty(video_id, reason="parse_error")
    if not isinstance(body, dict):
        return _empty(video_id, reason="unexpected_payload")

    titles = [
        {
            "title": entry.get("title"),
            "votes": entry.get("votes"),
            "locked": bool(entry.get("locked", False)),
            "uuid": entry.get("UUID"),
            "original": bool(entry.get("original", False)),
        }
        for entry in (body.get("titles") or [])
        if isinstance(entry, dict)
    ]
    thumbnails = [
        {
            "timestamp": _safe_float(entry.get("timestamp")),
            "votes": entry.get("votes"),
            "locked": bool(entry.get("locked", False)),
            "uuid": entry.get("UUID"),
            "original": bool(entry.get("original", False)),
        }
        for entry in (body.get("thumbnails") or [])
        if isinstance(entry, dict)
    ]

    payload = {
        "source": "sponsor.ajay.app/dearrow",
        "video_id": video_id,
        "titles": titles,
        "thumbnails": thumbnails,
        "best_title": titles[0] if titles else None,
        "best_thumbnail": thumbnails[0] if thumbnails else None,
        "casual_votes": body.get("casualVotes"),
        "random_time": body.get("randomTime"),
        "video_duration": _safe_float(body.get("videoDuration")),
    }
    write_json(job_dir(job_id) / "dearrow.json", payload)
    return payload


def _empty(video_id: str, *, reason: str) -> dict[str, Any]:
    return {
        "source": "sponsor.ajay.app/dearrow",
        "video_id": video_id,
        "titles": [],
        "thumbnails": [],
        "best_title": None,
        "best_thumbnail": None,
        "note": reason,
    }


def _safe_float(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None
