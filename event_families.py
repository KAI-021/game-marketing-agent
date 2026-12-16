"""Full-window event families and balanced samples for editorial review."""
import json
from pathlib import Path
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

# Language-independent parent concepts. Keep editions in separate calendar years.
FAMILIES = {
    "Christmas": r"christmas|xmas|圣诞|聖誕|クリスマス",
    "IJL": r"\bijl\b|identity v japan league|第五人格日本プロリーグ",
    "First Kitchen": r"first\s*kitchen|ファーストキッチン",
}


GAME_RULES = json.loads(Path(__file__).with_name("games.json").read_text(encoding="utf8"))


def video(post):
    return parse_qs(urlparse(post.get("url", "")).query).get("v", [""])[0]


def alias_pattern(aliases):
    names = defaultdict(set)
    for name, variants in aliases.items():
        for alias in (name, *variants):
            names[alias.casefold()].add(name)
    # These words occur without character meaning in normal editorial prose.
    ambiguous = {"gaming", "amber", "jean", "lisa", "barbara", "noelle", "charlotte", "candace",
                 "sethos", "mona", "dori", "layla", "chevreuse"}
    index = {alias: next(iter(owners)) for alias, owners in names.items()
             if len(owners) == 1 and alias not in ambiguous and alias != next(iter(owners)).casefold()}
    terms = []
    for alias in sorted(index, key=len, reverse=True):
        pattern = re.escape(alias)
        if re.search(r"[a-zа-яё]", alias, re.I):
            pattern = rf"(?<![A-Za-zА-Яа-яЁё0-9]){pattern}(?![A-Za-zА-Яа-яЁё0-9])"
        terms.append(pattern)
    return re.compile("|".join(terms) or r"(?!)", re.I), index


_GENSHIN_NAMES = json.loads(Path(__file__).with_name("genshin_names.json").read_text(encoding="utf-8"))["characters"]
for name, variants in GAME_RULES["genshin"].get("entity_aliases", {}).items():
    _GENSHIN_NAMES[name] = [*_GENSHIN_NAMES.get(name, []), *variants]
_GENSHIN_PATTERN, _GENSHIN_INDEX = alias_pattern(_GENSHIN_NAMES)


def canonical_names(game, text):
    if game == "genshin":
        return _GENSHIN_PATTERN.sub(lambda match: _GENSHIN_INDEX.get(match[0].casefold(), match[0]), text)
    for name, aliases in GAME_RULES.get(game, {}).get("entity_aliases", {}).items():
        for alias in aliases:
            pattern = re.escape(alias)
            if alias.isascii() and alias[0].isalnum() and alias[-1].isalnum():
                pattern = rf"(?<![A-Za-z0-9]){pattern}(?![A-Za-z0-9])"
            text = re.sub(pattern, lambda _: name, text, flags=re.I)
    return text


def matching_families(post, field="text"):
    text = post.get(field) or ""
    game = post.get("game")
    text = canonical_names(game, text).casefold()
    rules = GAME_RULES.get(game, {})
    # Launch hashtags can name subjects unrelated to the body.
    body = re.sub(r"#[^\s#]+#?", "", text) if game == "genshin" else text
    for rule in rules.get("campaign_rules", []):
        if rule.get("story_pattern") and re.search(rule["story_pattern"], body):
            published = datetime.fromisoformat(post["published"].replace("Z", "+00:00"))
            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)
            before_release = published < datetime.fromisoformat(rule["story_available_at"])
            teaser_reaction = bool(re.search(rule["story_teaser_pattern"], body))
            name = rule["story_preview_name"] if before_release or teaser_reaction else rule["story_name"]
            yield (name, rule["edition"], game)
            return
        if (re.search(rule["version_pattern"], body) and re.search(rule["overview_pattern"], body)
                and not re.search(rule["standalone_pattern"], body) and sum(
                name.casefold() in body for name in rule["entities"]) != 1):
            yield (rule["name"], rule["edition"], game)
            return
    for name, aliases in rules.get("event_aliases", {}).items():
        if any(alias.casefold() in body for alias in aliases):
            yield (name, post["published"][:4], game)
    for name, pattern in FAMILIES.items():
        if re.search(pattern, text, re.I):
            yield (name, post["published"][:4], game)


def family(post, field="text"):
    return next(matching_families(post, field), None)


def balanced_sample(posts, limit=192):
    """Round robin by platform and language, then video. Keep full membership separately."""
    buckets = defaultdict(lambda: defaultdict(list))
    for post in posts:
        mechanics = bool(re.search(
            r"技能|反制|克制|冷却|判定|削弱|加强|牵制|救援|天赋|スキル|クールダウン|対策|弱体化|強化|"
            r"\b(?:cooldowns?|hitboxes?|counterplay|nerfs?|buffs?|abilities|skill interactions)\b",
            post["text"], re.I))
        key = (post["source"], post["lang"].split(",")[0], mechanics)
        buckets[key][video(post)].append(post)
    queues = {}
    for key, videos in buckets.items():
        ranked = [sorted(rows, key=lambda p: (p.get("engagement_percentile") or 0, p["published"]), reverse=True)
                  for rows in videos.values()]
        queues[key] = [rows[i] for i in range(max(map(len, ranked))) for rows in ranked
                       if i < len(rows) and (not video(rows[i]) or i < 12)]
    result = []
    sources = Counter()
    video_counts = Counter()
    family_counts = Counter()
    for i in range(max(map(len, queues.values()), default=0)):
        for (source, _, _), rows in queues.items():
            if i < len(rows) and sources[source] < 80:
                ident = video(rows[i])
                if ident and video_counts[ident] >= 12:
                    continue
                parent = family(rows[i])
                if parent and family_counts[parent] >= 10:
                    continue
                family_counts[parent] += 1
                video_counts[ident] += 1
                result.append(rows[i])
                sources[source] += 1
                if len(result) == limit:
                    return result
    return result


# Canonical terms improve cross-language lexical matching on named subjects.
ALIASES = {
    "furina": ("芙宁娜", "芙寧娜", "フリーナ"),
    "neuvillette": ("那维莱特", "那維萊特", "ヌヴィレット"),
    "luca balsa": ("卢卡·巴尔萨", "盧卡·巴爾薩", "ルカ・バルサー"),
    "aesop carl": ("伊索·卡尔", "イソップ・カール"),
    "public map": ("公共地图", "公共地圖", "公共マップ"),
    "furniture": ("家具",),
}


def canonical_text(post):
    text = canonical_names(post.get("game"), post["text"]).casefold()
    text = re.sub(r"https?://\S+|@\S+", " ", text)
    for name, aliases in ALIASES.items():
        for alias in aliases:
            text = text.replace(alias, " " + name + " ")
    return text.strip()


def membership_index(posts, events):
    from math import log, sqrt
    texts = [canonical_text(p) for p in posts]
    counts = [Counter(text[i:i+3] for i in range(len(text)-2)) for text in texts]
    frequency = Counter(term for row in counts for term in row)
    inverted = defaultdict(list)
    vectors = []
    for i, row in enumerate(counts):
        weights = {t: n * (1 + log((1+len(posts))/(1+frequency[t]))) for t,n in row.items()}
        norm = sqrt(sum(v*v for v in weights.values())) or 1
        vector = {t: w/norm for t,w in weights.items()}
        vectors.append(vector)
        for term, value in vector.items():
            inverted[term].append((i, value))
    positions = {p["id"]: i for i, p in enumerate(posts)}
    result = {}
    from datetime import date
    for event in events:
        for cited in event["evidence"]:
            ident = cited["id"]
            if ident in result:
                continue
            row = positions[ident]
            scores = Counter()
            for term, weight in vectors[row].items():
                for i, value in inverted[term]:
                    scores[i] += weight * value
            day = date.fromisoformat(cited["published"][:10])
            result[ident] = [posts[i] for i, score in scores.items()
                             if score >= .58 and len(texts[i]) >= 12
                             and abs((date.fromisoformat(posts[i]["published"][:10])-day).days) <= 14]
    return result


def combine(events, posts):
    similar = membership_index(posts, events)
    families = defaultdict(list)
    contexts = defaultdict(set)
    for post in posts:
        direct = tuple(matching_families(post))
        for title_key in matching_families(post, "video_title"):
            if title_key in direct:
                continue
            contexts[title_key].add(post["id"])
        for key in direct:
            families[key].append(post)
    grouped = {}
    for i, event in enumerate(events):
        citations = event["evidence"]
        votes = Counter(family(p) for p in citations)
        key, count = votes.most_common(1)[0]
        if key is None:
            title_probe = {**citations[0], "text": f"{event.get('title', '')} {event.get('title_zh', '')}", "video_title": ""}
            key = family(title_probe)
            count = len(citations) if key else 0
        if key is None or count <= len(citations) / 2:
            key = ("candidate", i)
            related = {q["id"] for p in citations for q in similar.get(p["id"], [])}
            for existing, items in grouped.items():
                if existing[0] == "candidate" and any(
                        sum(p["id"] in related for p in child["evidence"]) > len(child["evidence"]) / 2
                        for child in items):
                    key = existing
                    break
        grouped.setdefault(key, []).append(event)
    for key, rows in families.items():
        topic_type = GAME_RULES.get(key[2], {}).get("version_topics", {}).get(key[0])
        if not topic_type or key in grouped:
            continue
        evidence = [dict(post, quote=post["text"].strip()[:160]) for post in rows[:4]]
        grouped[key] = [dict(title=key[0], title_zh=key[0],
                             demand="Unverified", sentiment="Unverified",
                             angle="Explain the game content discussed in these posts.",
                             angle_zh="从原帖提到的游戏内容切入", kind="topic",
                             event_type=topic_type, attribution="unclear", material_availability="unknown",
                             hot_post_qualified=False, topic_terms=[], evidence=evidence)]
    total = len(events)
    audit = {"before": total, "after": len(grouped), "total": total*(total-1)//2,
             "pairs": sum(len(v)*(len(v)-1)//2 for v in grouped.values())}
    result = []
    for key, children in grouped.items():
        parent = children[0].copy()
        quotes = {p["id"]: p for e in children for p in e["evidence"]}
        game = children[0]["evidence"][0].get("game")
        if game == "genshin":
            def headline_key(child):
                title = canonical_names(game, child["title_zh"])
                title = re.sub(r"《原神》|角色|片|玩家|社区|引发|受|关注|期待|反响|反应|讨论|dawnbreak|破晓", "", title, flags=re.I)
                return re.sub(r"[^\w]", "", title)
            children = list({headline_key(child): child for child in reversed(children)}.values())[::-1]
        members = {p["id"]: p for p in families.get(key, [])}
        if key[0] in GAME_RULES.get(key[-1], {}).get("version_topics", {}) and members:
            quotes = {ident: post for ident, post in quotes.items() if ident in members}
            if not quotes:
                quotes = {p["id"]: dict(p, quote=p["text"].strip()[:160]) for p in list(members.values())[:4]}
        else:
            members.update({p["id"]: p for ident in quotes for p in similar.get(ident, [])})
            members.update(quotes)
        parent["context_ids"] = sorted(contexts.get(key, set()) - members.keys())
        rows = list(members.values())
        if key in families:
            parent["title"] = f"{key[1]} {key[0]}"
            if key[0] in GAME_RULES.get(key[2], {}).get("version_topics", {}):
                parent["editorial_anchor"] = True
            if key[0] == "Christmas" and any(
                    p.get("source") == "YouTube" and p.get("video_channel_kind") != "discovered"
                    and family(p, "video_title") == key for p in rows):
                parent.update(event_type="official_update", attribution="official_trigger")
            parent["title_zh"] = f"{key[1]} 年" + {"Christmas": "圣诞活动", "IJL": " IJL 赛事", "First Kitchen": " First Kitchen 联动"}.get(key[0], key[0])
            if any(rule.get("story_preview_name") == key[0] for rule in
                   GAME_RULES.get(game, {}).get("campaign_rules", [])):
                parent["story_preview"] = True
            if game == "genshin" and key[0] not in FAMILIES:
                parent["title_zh"] = key[0]
                parent["title"] = children[0]["title"]
        parent.update(group_audit=audit, member_count=len(rows), evidence=list(quotes.values())[:4],
                      subtopics=[e["title"] for e in children], subtopics_zh=[e["title_zh"] for e in children],
                      distinct_authors=len({(p["source"], p.get("instance"), p["author_id"]) for p in rows if p.get("author_id")}),
                      platform_count=len({p["source"] for p in rows}),
                      language_count=len({p["lang"].split(",")[0] for p in rows if not p["lang"].startswith("und")}),
                      member_times=[{k:p.get(k) for k in ("source","id","post_id","origin","published","lang","instance","author_id","text","video_title","video_channel_kind","url","likes","reposts","replies","quotes","engagement_percentile","engagement_sample_size","relative_engagement")} for p in rows],
                      span=(min(p["published"] for p in rows)[:10], max(p["published"] for p in rows)[:10]))
        peak = max((p for p in rows if p.get("engagement_percentile") is not None and
                    any(p.get(k) for k in ("likes","reposts","replies","quotes"))),
                   key=lambda p:p["engagement_percentile"], default=None)
        if peak:
            parent["percentile_note"] = (peak["source"], round(100*peak["engagement_percentile"]), peak["engagement_sample_size"])
        result.append(parent)
    return result


def merge_reviewed(families, groups):
    """Retain original memberships and count each post once after editorial grouping."""
    seen = set()
    parents = {}
    for group in groups if isinstance(groups, list) else []:
        if not isinstance(group, list) or not all(type(i) is int and 0 <= i < len(families) for i in group):
            continue
        ids = sorted(set(group))
        ids = [i for i in ids if not families[i].get("editorial_anchor")]
        if len(ids) < 2 or seen.intersection(ids):
            continue
        seen.update(ids)
        parents[ids[0]] = ids
    output = []
    for i, parent in enumerate(families):
        if i in seen and i not in parents:
            continue
        children = [families[j] for j in parents.get(i, [i])]
        if len(children) > 1:
            members = {p["id"]: p for c in children for p in c["member_times"]}
            parent["context_ids"] = sorted({ident for child in children for ident in child.get("context_ids", [])} - members.keys())
            rows = list(members.values())
            quotes = {p["id"]:p for c in children for p in c["evidence"]}
            parent.update(member_times=rows, member_count=len(rows), evidence=list(quotes.values())[:4],
                          span=(min(c["span"][0] for c in children), max(c["span"][1] for c in children)),
                          distinct_authors=len({(p["source"],p.get("instance"),p["author_id"]) for p in rows if p.get("author_id")}),
                          platform_count=len({p["source"] for p in rows}),
                          language_count=len({p["lang"].split(",")[0] for p in rows if p.get("lang") and not p["lang"].startswith("und")}))
            for field in ("subtopics", "subtopics_zh"):
                parent[field] = list(dict.fromkeys(x for c in children for x in c[field]))
            peaks = [c["percentile_note"] for c in children if c.get("percentile_note")]
            if peaks:
                parent["percentile_note"] = max(peaks, key=lambda v:v[1])
        output.append(parent)
    if output:
        audit = output[0]["group_audit"]
        audit["after"] = len(output)
        audit["pairs"] = sum(len(e["subtopics"])*(len(e["subtopics"])-1)//2 for e in output)
    return output

