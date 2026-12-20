"""Recent official Genshin posts for character-promo factual context."""

from html import unescape
from html.parser import HTMLParser
import re

import requests

from hook_patterns import hook_subject


API = "https://bbs-api-os.hoyolab.com/community/post/wapi/"
OFFICIAL_AUTHOR = "1015537"


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        if tag in ("p", "br", "li", "div"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def _get(name, params):
    response = requests.get(API + name, params=params, timeout=12)
    response.raise_for_status()
    body = response.json()
    if body.get("retcode") != 0 or not isinstance(body.get("data"), dict):
        raise ValueError("Official news feed returned an invalid response")
    return body["data"]


def _excerpt(content, title, subject):
    parser = _Text()
    parser.feed(content)
    plain = re.sub(r"\s+", " ", unescape("".join(parser.parts))).strip()
    found = plain.casefold().find(subject.casefold())
    start = max(0, found - 120) if found >= 0 else 0
    return plain[start:start + 950]


def character_sources(event):
    """Return cited official posts about the selected character, not player comments."""
    subject, _ = hook_subject("genshin", event)
    if subject == "Genshin Impact" or len(subject) < 3:
        return []
    candidates = []
    for category, count in ((3, 50), (1, 8)):
        rows = _get("getNewsList", {"gids": 2, "type": category, "page_size": count}).get("list", [])
        for row in rows:
            post = row.get("post") or {}
            author = row.get("user") or {}
            if str(author.get("uid")) != OFFICIAL_AUTHOR:
                continue
            title = str(post.get("subject") or "")
            if category == 3 and subject.casefold() not in title.casefold():
                continue
            if category == 1 and not re.search(r"update details|version.*update|版本.*公告", title, re.I):
                continue
            candidates.append((post.get("post_id"), title))
    sources = []
    for ident, title in candidates[:10]:
        if not ident:
            continue
        detail = _get("getPostFull", {"post_id": ident}).get("post") or {}
        if str((detail.get("user") or {}).get("uid")) != OFFICIAL_AUTHOR:
            continue
        post = detail.get("post") or {}
        excerpt = _excerpt(str(post.get("content") or ""), title, subject)
        if len(excerpt) < 40 or subject.casefold() not in f"{title} {excerpt}".casefold():
            continue
        sources.append({"title": title, "url": f"https://www.hoyolab.com/article/{ident}",
                        "excerpt": excerpt})
        if len(sources) == 5:
            break
    return sources
