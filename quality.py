import argparse
import json
import re
from collections import Counter
from contextlib import closing
from datetime import timedelta, timezone

from pipeline import COLLECTORS, GAMES, db, now, utc

SHANGHAI = timezone(timedelta(hours=8))
PROMOTION = re.compile(
    r"#vgencomm\b|\b(?:commissions? open|commission slots?|use my code|sponsored by|affiliate link)\b"
    r"|\b(?:gumroad|ko-fi|patreon|vgen)\.(?:com|co)\b|\b(?:buy now|dm (?:me )?for prices?)\b",
    re.I,
)


def summarize(game, *, hours=24, at=None):
    at = (at or now()).astimezone(SHANGHAI)
    edge = at.replace(minute=0, second=0, microsecond=0)
    starts = [edge - timedelta(hours=i) for i in reversed(range(hours))]
    with closing(db()) as conn:
        posts = list(conn.execute(
            "SELECT * FROM posts WHERE game=? AND origin='automatic' AND collected<=?",
            (game, at.astimezone(timezone.utc).isoformat())))
        logs = list(conn.execute("SELECT * FROM runs WHERE game=? AND time<=? ORDER BY time DESC,rowid DESC",
                                 (game, at.astimezone(timezone.utc).isoformat())))
    sources = []
    for source in COLLECTORS:
        rows = [row for row in posts if row["source"] == source]
        latest = next((row for row in logs if row["source"] == source), None)
        bins = Counter(utc(row["published"]).astimezone(SHANGHAI).replace(
            minute=0, second=0, microsecond=0) for row in rows if utc(row["published"]) <= at)
        language = Counter(row["lang"].split(",")[0].split("-")[0].lower() for row in rows)
        promotion = sum(bool(PROMOTION.search(row["text"])) for row in rows)
        duplicates = (latest["count"] - latest["distinct_count"]
                      if latest and latest["distinct_count"] is not None else None)
        sources.append({
            "platform": source, "status": latest["status"] if latest else "not_checked",
            "reason": latest["detail"] if latest else "", "total": len(rows),
            "language_labels": dict(language.most_common()), "suspected_promotion": promotion if rows else None,
            "suspected_bot": None, "batch_duplicates": duplicates, "last_batch_received": latest["count"] if latest else None,
            "instances": sorted({row["instance"] for row in rows if row["instance"]}),
            "oldest_published": min((row["published"] for row in rows), default=None),
            "newest_published": max((row["published"] for row in rows), default=None),
            "per_hour": {hour.strftime("%m-%d %H:%M"): bins[hour] if rows else None for hour in starts},
        })
    return sources


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--as-of", help="Snapshot timestamp with a time zone")
    args = parser.parse_args()
    snapshot = utc(args.as_of) if args.as_of else now()
    print(json.dumps({"as_of": snapshot.astimezone(SHANGHAI).isoformat(),
                      "games": {game: summarize(game, hours=args.hours, at=snapshot) for game in GAMES}},
                     ensure_ascii=False, indent=2))
