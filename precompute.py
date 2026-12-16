"""Shared precomputation path for the dashboard and scheduled collection."""
import hashlib
import json
from contextlib import closing
from time import perf_counter

import pipeline as p

REVISION = "editorial-selection-v36"


def signature(game, window, posts):
    digest = hashlib.sha256(f"{REVISION}:{game}:{window}:{p.now().date()}".encode())
    for post in posts:
        digest.update(json.dumps([post.get(k) for k in (
            "id","source","post_id","text","video_title","video_channel_kind","lang","published","author_id",
            "likes","reposts","replies","quotes","hashtags")], ensure_ascii=False).encode())
    return digest.hexdigest()


def cached(key):
    with closing(p.db()) as conn:
        row = conn.execute("SELECT result FROM topic_cache WHERE signature=?", (key,)).fetchone()
    return json.loads(row[0]) if row else None


def prepare(key, posts):
    result = cached(key)
    if result is not None:
        return result
    timings = {}
    events = p.analyze(posts, timings)
    result = {"revision":REVISION,"events":events,"time":p.now().isoformat(),"timings":timings}
    with closing(p.db()) as conn, conn:
        conn.execute("INSERT OR REPLACE INTO topic_cache VALUES (?,?)", (key,json.dumps(result)))
    return result


if __name__ == "__main__":
    for game in p.GAMES:
        statuses = p.collect(game)
        rows = p.evidence(game, since=p.discussion_start("1 month"))
        posts, _ = p.filter_relevant_posts(game, rows)
        if posts and any(status == "ok" for _,status,_,_ in statuses):
            result = prepare(signature(game, "1 month", posts), posts)
            # Export public editorial evidence only, without internal author identifiers.
            payload = json.loads(json.dumps(result))
            for event in (topic for root in payload["events"] for topic in (root, *root.get("family_angles", []))):
                for item in event.get("member_times", []):
                    item.pop("text", None)
                for item in event.get("member_times", []) + event.get("evidence", []):
                    item.pop("author_id", None)
                    if "quote" in item:
                        item["text"] = item["quote"]
            target = p.ROOT / "prepared"
            target.mkdir(exist_ok=True)
            (target / f"{game}.json").write_text(json.dumps(payload,ensure_ascii=False),encoding="utf8")
