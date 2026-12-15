import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

import requests

from pipeline import DATA, ROOT

MAX_MEDIA_BYTES = 48 * 1024 * 1024
MAX_DOWNLOADS = 3


def read_catalog():
    default_catalog = json.loads((ROOT / "media_sources.json").read_text(encoding="utf-8"))
    assigned = os.getenv("CAPSTONE_ASSET_CATALOG")
    if not assigned:
        return default_catalog
    custom = json.loads(Path(assigned).read_text(encoding="utf-8-sig"))
    if (not isinstance(custom, dict) or not isinstance(custom.get("download_hosts"), list)
            or not all(isinstance(host, str) for host in custom["download_hosts"])
            or not isinstance(custom.get("entries"), list)):
        raise ValueError("A custom media catalog needs download_hosts and entries lists")
    for entry in custom["entries"]:
        fields = ("id", "game", "mode", "title", "source_url")
        if not isinstance(entry, dict) or not all(isinstance(entry.get(field), str) for field in fields):
            raise ValueError("Each media catalog entry needs an ID, game, mode, title, and source URL")
        checked_url(entry["source_url"])
        if entry["mode"] not in {"reference_only", "approved_download"}:
            raise ValueError("The media catalog contains an unsupported acquisition mode")
        if entry["mode"] == "approved_download" and not all(isinstance(entry.get(field), str) for field in
                ("download_url", "credit", "permission", "tags", "sha256")):
            raise ValueError("Approved downloads need a direct URL, credit, usage basis, tags, and a checksum")
    return {
        "download_hosts": sorted(set(default_catalog["download_hosts"] + custom["download_hosts"])),
        "entries": list({entry["id"]: entry for entry in default_catalog["entries"] + custom["entries"]}.values()),
    }


def checked_url(url):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.port not in (None, 443)):
        raise ValueError("The catalog URL must be HTTPS without credentials or a custom port")
    return parsed


def video_signature(data):
    return data[4:8] in {b"ftyp", b"moov", b"mdat", b"wide"} or data.startswith(b"\x1a\x45\xdf\xa3")


def fetch_media(entry, allowed_hosts, cache):
    ident = entry["id"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", ident):
        raise ValueError("Invalid catalog asset ID")
    if entry["mode"] != "approved_download":
        raise ValueError("This entry is a reference and cannot be downloaded")
    if not all(entry.get(field, "").strip() for field in ("source_url", "credit", "permission", "tags")):
        raise ValueError("Approved downloads require a source, credit, usage basis, and matching tags")
    checked_url(entry["source_url"])
    source = checked_url(entry["download_url"])
    if source.hostname not in allowed_hosts:
        raise ValueError("The direct media host is not allowlisted")
    expected = entry.get("sha256", "").lower()
    if not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError("An approved download needs a SHA-256 checksum")

    cache.mkdir(parents=True, exist_ok=True)
    stored = cache / f"{ident}-{expected}.video"
    if stored.is_file() and stored.stat().st_size <= MAX_MEDIA_BYTES:
        existing = stored.read_bytes()
        if video_signature(existing) and hashlib.sha256(existing).hexdigest() == expected:
            return existing

    deadline = monotonic() + 35
    try:
        with requests.get(entry["download_url"], stream=True, timeout=(6, 20),
                          allow_redirects=False) as response:
            if response.status_code != 200:
                raise ValueError(f"Direct media server returned HTTP {response.status_code}")
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
            if not (content_type.startswith("video/") or content_type == "application/octet-stream"):
                raise ValueError("The URL did not return a direct video file")
            length = response.headers.get("Content-Length", "")
            if length.isdigit() and int(length) > MAX_MEDIA_BYTES:
                raise ValueError("The direct video file exceeds 48 MB")
            payload = bytearray()
            for chunk in response.iter_content(chunk_size=128 * 1024):
                if monotonic() > deadline:
                    raise ValueError("The direct media download exceeded its time budget")
                if len(payload) + len(chunk) > MAX_MEDIA_BYTES:
                    raise ValueError("The direct video file exceeds 48 MB")
                payload.extend(chunk)
    except requests.RequestException:
        raise ValueError("Direct media download failed") from None
    content = bytes(payload)
    if not video_signature(content) or hashlib.sha256(content).hexdigest() != expected:
        raise ValueError("The downloaded file failed the video signature or checksum check")
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as temporary:
        temporary.write(content)
        temporary_path = Path(temporary.name)
    try:
        temporary_path.replace(stored)
    finally:
        temporary_path.unlink(missing_ok=True)
    return content


def acquire(game, config, cache=None):
    results, files, tags, credits = [], {}, {}, {}
    available = [entry for entry in config["entries"] if entry["game"] == game]
    fetch_count = 0
    for entry in available:
        row = {"Asset": entry["title"], "Status": "Reference only", "Source": entry["source_url"]}
        if entry["mode"] == "approved_download" and fetch_count < MAX_DOWNLOADS:
            fetch_count += 1
            try:
                file = fetch_media(entry, set(config["download_hosts"]), cache or DATA / "asset-cache")
            except (ValueError, KeyError, OSError) as exc:
                row["Status"] = str(exc) if isinstance(exc, ValueError) else "Catalog entry could not be read"
            else:
                label = "Catalog: " + entry["id"]
                files[label] = file
                tags[label] = entry["tags"]
                credits[label] = {key: entry[value] for key, value in (
                    ("source", "source_url"), ("credit", "credit"), ("permission", "permission")
                )}
                row["Status"] = "Ready for matching"
        elif entry["mode"] == "approved_download":
            row["Status"] = "Deferred by the per-run download cap"
        results.append(row)
    return results, files, tags, credits
