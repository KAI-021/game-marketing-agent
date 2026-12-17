"""Find related YouTube shorts and analyze their visible cover design."""
import base64
import re
from datetime import datetime, timedelta, timezone

import requests

from hook_patterns import hook_subject
from pipeline import chat, config_value, youtube_request

SEARCH_DAYS = 60
MAX_IMAGE_BYTES = 2 * 1024 * 1024


def duration_seconds(value):
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value or "")
    return sum(int(part or 0) * scale for part, scale in zip(match.groups(), (3600, 60, 1))) if match else 0


def find_three(game, event):
    """Select by topic relevance and views per day; this is not a viral-performance claim."""
    key = config_value("YOUTUBE_API_KEY")
    if not key:
        raise ValueError("Configure YOUTUBE_API_KEY to find benchmark videos")
    subject, _ = hook_subject(game, event)
    game_name = "Identity V" if game == "identityv" else "Genshin Impact"
    query = f"{game_name} {subject} shorts"
    since = (datetime.now(timezone.utc) - timedelta(days=SEARCH_DAYS)).isoformat().replace("+00:00", "Z")
    search = youtube_request("search", key, part="snippet", type="video", q=query,
                             videoDuration="short", order="viewCount", maxResults=35,
                             publishedAfter=since)
    ids = [row.get("id", {}).get("videoId") for row in search.get("items", [])]
    ids = [ident for ident in ids if ident]
    if not ids:
        return []
    detail = youtube_request("videos", key, part="snippet,contentDetails,statistics", id=",".join(ids))
    terms = [word.casefold() for word in re.findall(r"[A-Za-z0-9]{3,}", subject)
             if word.casefold() not in {"the", "and", "for", "2026", "version"}]
    found = []
    for row in detail.get("items", []):
        snippet = row.get("snippet", {})
        title = snippet.get("title", "")
        text = f"{title} {snippet.get('description', '')[:150]}".casefold()
        if terms and not any(term in text for term in terms):
            continue
        duration = duration_seconds(row.get("contentDetails", {}).get("duration"))
        if not 3 <= duration <= 90:
            continue
        published = snippet.get("publishedAt", "")
        try:
            age_days = max(1, (datetime.now(timezone.utc) - datetime.fromisoformat(
                published.replace("Z", "+00:00"))).days)
        except ValueError:
            continue
        views = int(row.get("statistics", {}).get("viewCount") or 0)
        thumbnail = (snippet.get("thumbnails", {}).get("high") or
                     snippet.get("thumbnails", {}).get("medium") or {}).get("url")
        if views <= 0 or not thumbnail:
            continue
        found.append({"id": row["id"], "title": title, "url": f"https://www.youtube.com/watch?v={row['id']}",
                      "channel": snippet.get("channelTitle", ""), "published": published,
                      "duration": duration, "views": views, "views_per_day": round(views / age_days),
                      "thumbnail": thumbnail, "collected_at": datetime.now(timezone.utc).isoformat()})
    return sorted(found, key=lambda item: (item["views_per_day"], item["views"]), reverse=True)[:3]


def analyze_covers(videos):
    """One model call for at most three covers; never infer moving footage or speech."""
    selected = videos[:3]
    images = []
    for video in selected:
        url = video["thumbnail"]
        if not url.startswith(("https://i.ytimg.com/", "https://img.youtube.com/")):
            raise ValueError("Unexpected thumbnail host")
        response = requests.get(url, timeout=15, stream=True)
        response.raise_for_status()
        if int(response.headers.get("Content-Length") or 0) > MAX_IMAGE_BYTES:
            raise ValueError("Benchmark cover exceeds the image size limit")
        data = response.raw.read(MAX_IMAGE_BYTES + 1)
        response.close()
        if len(data) > MAX_IMAGE_BYTES:
            raise ValueError("Benchmark cover exceeds the image size limit")
        images.extend([{"type": "text", "text": f"Video {video['id']}: {video['title']}"},
                       {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," +
                        base64.b64encode(data).decode("ascii")}}])
    result = chat(
        'Analyze ONLY these YouTube cover images and their titles. For each video, describe the visible focal point, '
        'readable cover text, attention mechanism, and one reusable design idea in Simplified Chinese. '
        'Do not describe the first three seconds, moving scenes, speech, or audience response. '
        'Do not infer that high views were caused by the cover. Return JSON '
        '{"covers":[{"id":"","focal_point_zh":"","cover_text":"","mechanism_zh":"",'
        '"reuse_zh":"","limits_zh":""}]}. Include every supplied video id exactly once.',
        {"videos": [{"id": row["id"], "title": row["title"], "views": row["views"]}
                    for row in selected]}, image_blocks=images)
    by_id = {row["id"]: row for row in result.get("covers", []) if isinstance(row, dict) and row.get("id")}
    if set(by_id) != {row["id"] for row in selected}:
        raise ValueError("Cover analysis did not return all selected videos")
    return by_id
