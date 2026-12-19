import argparse
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
import time

import pipeline as p
from asset_catalog import acquire, checked_url, read_catalog, video_signature
from video import ffmpeg_binary

MAX_UPLOAD_BYTES = 200 * 1024 * 1024
MAX_BATCH_BYTES = 500 * 1024 * 1024


def database():
    p.DATA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(p.DATA / "media.sqlite3", timeout=15)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS media (
            game TEXT, digest TEXT, title TEXT, source TEXT, credit TEXT, permission TEXT,
            tags TEXT, duration REAL, payload BLOB, added TEXT,
            PRIMARY KEY (game, digest)
        );
        CREATE TABLE IF NOT EXISTS media_references (
            game TEXT, url TEXT, title TEXT, publisher TEXT, platform TEXT,
            published TEXT, checked TEXT, PRIMARY KEY (game, url)
        );
        CREATE TABLE IF NOT EXISTS media_runs (
            game TEXT, time TEXT, source TEXT, status TEXT, count INTEGER, details TEXT
        );
    """)
    return db


def tokens(text):
    stop = {"about", "after", "another", "before", "clip", "editorial", "footage", "from", "game",
            "gameplay", "identity", "into", "official", "only", "preview", "scene", "shot", "show",
            "source", "story", "that", "their", "then", "this", "trailer", "using", "video", "with"}
    return set(re.findall(r"\b[a-z][a-z0-9-]{2,}\b", text.casefold())) - stop


def measure(payload):
    if len(payload) > MAX_UPLOAD_BYTES or not video_signature(payload):
        raise ValueError("Use a valid MP4, MOV, MKV, or WebM video of at most 200 MB.")
    with tempfile.TemporaryDirectory(prefix="capstone-media-") as directory:
        path = Path(directory) / "input.video"
        path.write_bytes(payload)
        process = subprocess.run(
            [ffmpeg_binary(), "-hide_banner", "-nostdin", "-i", str(path),
             "-map", "0:v:0", "-frames:v", "1", "-f", "null", "-"],
            capture_output=True, timeout=20,
        )
    match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", process.stderr.decode("utf-8", "replace"))
    if not match or process.returncode:
        raise ValueError("FFmpeg could not decode a video frame and determine the clip duration.")
    hour, minute, second = map(float, match.groups())
    return hour * 3600 + minute * 60 + second


def save_media(game, payload, title, source, credit, permission, tags=""):
    if not all(value.strip() for value in (title, source, credit, permission)):
        raise ValueError("A title, source, credit, and usage basis are required.")
    if source != "Self-recorded":
        checked_url(source)
    words = tokens(title + " " + tags)
    if not words:
        raise ValueError("Provide a descriptive English title or matching tags.")
    digest = sha256(payload).hexdigest()
    with closing(database()) as db:
        if db.execute("SELECT 1 FROM media WHERE game=? AND digest=?", (game, digest)).fetchone():
            return False
        duration = measure(payload)
        with db:
            result = db.execute(
                "INSERT OR IGNORE INTO media VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (game, digest, title, source, credit, permission, " ".join(sorted(words)),
                 duration, payload, p.now().isoformat()),
            )
            return result.rowcount == 1


def save_reference(game, url, title, publisher, platform, published=""):
    checked_url(url)
    if not title.strip() or not publisher.strip():
        raise ValueError("A title and publisher are required for reference links.")
    with closing(database()) as db, db:
        result = db.execute("INSERT OR IGNORE INTO media_references VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (game, url, title, publisher, platform, published, p.now().isoformat()))
        if not result.rowcount:
            db.execute("""UPDATE media_references SET title=?, publisher=?, platform=?, published=?, checked=?
                          WHERE game=? AND url=?""",
                       (title, publisher, platform, published, p.now().isoformat(), game, url))
        return result.rowcount == 1


def records(game):
    with closing(database()) as db:
        items = [dict(row) for row in db.execute(
            """SELECT digest,title,source,credit,permission,tags,duration,added FROM media
               WHERE game=? ORDER BY added DESC""", (game,))]
        refs = [dict(row) for row in db.execute(
            "SELECT url,title,publisher,platform,published,checked FROM media_references WHERE game=? "
            "ORDER BY COALESCE(NULLIF(published,''), checked) DESC", (game,))]
        runs = [dict(row) for row in db.execute(
            """SELECT time,source,status,count,details FROM media_runs WHERE game=?
               ORDER BY time DESC LIMIT 15""", (game,))]
    return items, refs, runs


def read_file(game, digest):
    with closing(database()) as db:
        row = db.execute("SELECT payload FROM media WHERE game=? AND digest=?", (game, digest)).fetchone()
    if not row:
        raise ValueError("A selected source file is no longer in the media library.")
    return row["payload"]


def copy_file_to_path(game, digest, destination):
    """Stream a library clip from SQLite without loading its entire BLOB into RAM."""
    with closing(database()) as db:
        row = db.execute("SELECT rowid FROM media WHERE game=? AND digest=?", (game, digest)).fetchone()
        if not row:
            raise ValueError("A selected source file is no longer in the media library.")
        with db.blobopen("media", "payload", row["rowid"], readonly=True) as source, open(destination, "wb") as output:
            while chunk := source.read(1024 * 1024):
                output.write(chunk)


def windows(items):
    result = {}
    for item in items:
        duration = item["duration"]
        # Short edited videos need tighter in-points so a 3-second shot is not
        # skipped between coarse 15-second candidate windows.
        stride = 5 if duration <= 90 else 15
        for start in range(0, min(3600, int(duration) + 1), stride):
            length = min(30, duration - start)
            if length >= 3:
                name = f"{item['title']} · {start}s · {item['digest'][:8]}"
                result[name] = {**item, "start": start, "length": length}
    return result


def suggest_media(scenes, clips):
    for scene in scenes:
        desired = tokens(scene["visual"] + " " + scene["narration"])
        matches = [(len(desired.intersection(clip["tags"].split())), name)
                   for name, clip in clips.items() if clip["length"] >= float(scene["seconds"])]
        score, name = max(matches, default=(0, ""), key=lambda item: item[0])
        scene["asset"] = name if score else ""
        if score:
            scene["start"] = clips[name]["start"]
    return scenes


def log(game, source, status, count, details=""):
    with closing(database()) as db, db:
        db.execute("INSERT INTO media_runs VALUES (?, ?, ?, ?, ?, ?)",
                   (game, p.now().isoformat(), source, status, count, details))


def discover_youtube(game):
    key = os.getenv("YOUTUBE_API_KEY")
    if not key:
        log(game, "YouTube", "Unavailable", 0, "YOUTUBE_API_KEY is not configured")
        return 0
    allowed = p.GAMES[game]["youtube_channels"]
    added = 0
    try:
        channels = p.youtube_request("channels", key, part="contentDetails,snippet", id=",".join(allowed))
        if not channels["items"]:
            raise ValueError("No allowlisted channels were returned")
        for channel in channels["items"]:
            if channel["id"] not in allowed:
                continue
            uploads = channel["contentDetails"]["relatedPlaylists"]["uploads"]
            response = p.youtube_request("playlistItems", key, part="snippet,contentDetails",
                                         playlistId=uploads, maxResults=10)
            for item in response["items"]:
                ident = item["contentDetails"]["videoId"]
                if not re.fullmatch(r"[\w-]{11}", ident, re.ASCII):
                    continue
                added += save_reference(game, f"https://www.youtube.com/watch?v={ident}",
                                        item["snippet"]["title"], channel["snippet"]["title"], "YouTube",
                                        item["contentDetails"].get("videoPublishedAt", ""))
    except (KeyError, TypeError, ValueError) as exc:
        log(game, "YouTube", "Failed", added, str(exc) if isinstance(exc, ValueError) else "Unexpected API response")
    else:
        log(game, "YouTube", "OK", added, "Recent uploads indexed as references")
    return added


def refresh_catalog(game, config):
    added = 0
    for item in config["entries"]:
        if item["game"] == game:
            added += save_reference(game, item["source_url"], item["title"],
                                    item.get("credit") or "Catalog publisher",
                                    checked_url(item["source_url"]).hostname)
    rows, files, tags, credits = acquire(game, config)
    imported = 0
    failures = []
    for name, payload in files.items():
        ident = name.removeprefix("Catalog: ")
        item = next(entry for entry in config["entries"] if entry["id"] == ident)
        try:
            imported += save_media(game, payload, item["title"], tags=tags[name], **credits[name])
        except (ValueError, OSError, subprocess.TimeoutExpired):
            failures.append(item["title"] + ": media validation failed")
    failures.extend(f"{row['Asset']}: {row['Status']}" for row in rows
                    if row["Status"] not in {"Reference only", "Ready for matching"})
    log(game, "Source catalog", "Partial" if failures else "OK", imported,
        " / ".join(failures) if failures else f"{added} new references")
    return imported


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Refresh media references and approved source files")
    parser.add_argument("game", choices=[*p.GAMES, "all"])
    parser.add_argument("--interval", type=int, default=0, help="Seconds between runs; omit to run once")
    args = parser.parse_args()
    if args.interval and args.interval < 60:
        parser.error("--interval must be at least 60 seconds")
    while True:
        for game in p.GAMES if args.game == "all" else [args.game]:
            try:
                count = refresh_catalog(game, read_catalog())
            except (ValueError, OSError) as exc:
                log(game, "Source catalog", "Failed", 0, str(exc))
                count = 0
            print(game, "catalog files added", count, "YouTube references added", discover_youtube(game), flush=True)
        if not args.interval:
            break
        time.sleep(args.interval)
