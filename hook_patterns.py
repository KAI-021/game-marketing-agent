"""Evidence-bound hook patterns shared by both games."""
import re

from pipeline import GAMES, chat

PATTERNS = {
    "pull": [("pull-choice", "Pull A, or save for B?", "Two verified banner characters side by side"), ("pull-value", "Is A worth your pulls?", "Character and pull currency")],
    "change": [("change-impact", "Your X just changed.", "Verified before-and-after gameplay"), ("change-question", "What changed for X?", "Official notice beside gameplay")],
    "story": [("story-detail", "Did you catch this X detail?", "Zoom into a verified official CG frame"), ("story-question", "Why are players revisiting X?", "Official scene then sourced player reactions")],
    "reward": [("reward-window", "Don't miss this free X.", "Verified reward screen and deadline"), ("reward-explain", "How do you claim X?", "Verified claim interface")],
    "debate": [("debate-split", "Players are split on X.", "Two sourced opposing comments"), ("debate-question", "What are players saying about X?", "Representative attributed comments")],
    "other": [("topic-question", "What's happening with X?", "Verified footage or original text graphic")],
}
TYPE_LABELS = {"pull": "Character pulls", "change": "Version change", "story": "Story or CG", "reward": "Event rewards", "debate": "Community debate", "other": "Other"}


def hook_subject(game, event):
    config = GAMES.get(game, {})
    title_pair = f"{event.get('title', '')} {event.get('title_zh', '')}".casefold()
    for name, aliases in [*config.get("event_aliases", {}).items(), *config.get("entity_aliases", {}).items()]:
        if any(alias.casefold() in title_pair for alias in [name, *aliases]):
            english = next((alias for alias in aliases if alias.isascii() and re.search(r"[A-Za-z]{3}", alias)), None)
            if english:
                return english, name
    title = re.sub(r"[^A-Za-z0-9 .'-]", " ", event.get("title") or "").strip()
    title = re.sub(r"\b(?:character discussion|player discussion|community feedback|version overview)\b",
                   "", title, flags=re.I).strip(" :-") or title
    words = title.split()
    subject = " ".join(words[:4]).rstrip(".,:;-")
    if not re.search(r"[A-Za-z]{3}", subject):
        subject = GAMES.get(game, {}).get("name", "Game update")
    return subject, event.get("title_zh") or subject


def default_hooks(game, event, topic_type):
    """Immediate, source-linked editorial fallbacks; no performance claim or model call."""
    if topic_type not in PATTERNS:
        return []
    evidence_ids = [row["id"] for row in event.get("evidence", []) if row.get("id") is not None][:3]
    if not evidence_ids:
        return []
    subject, subject_zh = hook_subject(game, event)
    endings = {
        "pull": ("Pull or save?", "Pull or save?", "Two character or banner names as original text graphics"),
        "change": ("What changed?", "What changed for players?", "A cited notice or original before and after graphic"),
        "story": ("What did you miss?", "What did players notice?", "A cited official scene or original text graphic"),
        "reward": ("What can you claim?", "What can players claim?", "A cited reward notice or original text graphic"),
        "debate": ("Why the debate?", "Why are players discussing it?", "Attributed player comments as original text graphics"),
        "other": ("What matters here?", "Why does this matter now?", "A cited source excerpt as an original text graphic"),
    }
    screen_end, voice_end, shot = endings[topic_type]
    if game == "identityv" and event.get("recommendation_family") == "identityv:分歧点" and topic_type == "story":
        screen_end = "What happens in-game?"
        voice_end = "What happens in-game?"
        shot = "Original title card naming Point of Divergence"
    # Leave enough room for a specific subject inside the spoken three-second opening.
    subject = " ".join(subject.split()[:max(1, 9 - len(voice_end.split()))])
    screen = f"{subject}: {screen_end}"
    voice = f"{subject}: {voice_end}"
    return [{"pattern_id": f"default-{topic_type}", "topic_type": topic_type,
             "on_screen_text": screen, "voiceover": voice, "first_shot": shot,
             "evidence_ids": evidence_ids, "title": screen, "opening_line": voice,
             "first_three_seconds": shot,
             "payoff": event.get("angle") or "Explain the cited player question.",
             "meaning_zh": f"{subject_zh}：" + ("游戏内剧情讲了什么？" if game == "identityv" and
                            event.get("recommendation_family") == "identityv:分歧点" else {
                                "pull": "抽还是攒？", "change": "改了什么？", "story": "有哪些值得注意的细节？",
                                "reward": "能领到什么？", "debate": "玩家争论什么？", "other": "为什么值得关注？"}[topic_type]),
             "source_kind": "editorial_default"}]


def infer_type(event):
    lane = str(event.get("editorial_lane") or event.get("lane") or "").lower()
    title = f"{event.get('title', '')} {event.get('title_zh', '')} {event.get('angle', '')} {event.get('angle_zh', '')}".lower()
    if lane == "decision" or re.search(r"抽卡|卡池|原石|pull|banner|primogem", title):
        return "pull"
    if re.search(r"补偿|奖励|福利|兑换码|reward|redeem|free", title):
        return "reward"
    if lane == "story" or re.search(r"剧情|预告|主线|魔神任务|cg|story|trailer", title):
        return "story"
    if lane == "balance" or re.search(r"改动|调整|加强|削弱|change|patch|buff|nerf", title):
        return "change"
    if re.search(r"争议|分歧|讨论|反馈|debate|controvers", title):
        return "debate"
    return "other"


def generate_hooks(game, event, topic_type):
    if topic_type not in PATTERNS:
        raise ValueError("Unknown hook topic type")
    evidence = [{"id": row["id"], "quote": row.get("quote") or row.get("text", ""), "url": row.get("url", "")}
                for row in event.get("evidence", []) if row.get("id") is not None][:20]
    if not evidence:
        raise ValueError("Hook generation requires cited source posts")
    patterns = [{"id": ident, "structure": structure, "first_shot": shot} for ident, structure, shot in PATTERNS[topic_type]]
    result = chat(
        'Write opening proposals for an English short about the approved game topic. Use only supplied posts for facts. '
        'Return one item per pattern: pattern_id, on_screen_text, voiceover, first_shot, evidence_ids, skipped_reason. '
        'Both English text fields must be at most 10 words and name a concrete person, event, decision, or change. '
        'Do not invent release status, rewards, dates, counts, official claims, or opposing sides. '
        'If evidence cannot fill a pattern, set skipped_reason and leave text blank. '
        'Use cleared official footage, user footage, or original text graphics; never fabricate gameplay. '
        'Return JSON {"hooks":[{...}]}.',
        {"game": game, "topic": event.get("title_zh") or event.get("title"),
         "angle": event.get("angle_zh") or event.get("angle"), "topic_type": topic_type,
         "evidence": evidence, "patterns": patterns})
    allowed = {row["id"] for row in evidence}
    known = {row["id"] for row in patterns}
    accepted = []
    for row in result.get("hooks", []):
        if not isinstance(row, dict) or row.get("pattern_id") not in known or row.get("skipped_reason"):
            continue
        ids = row.get("evidence_ids")
        fields = (row.get("on_screen_text"), row.get("voiceover"), row.get("first_shot"))
        if not isinstance(ids, list) or not ids or any(type(ident) is not int or ident not in allowed for ident in ids):
            continue
        if any(not isinstance(value, str) or not value.strip() for value in fields):
            continue
        if (len(re.findall(r"\b[\w'-]+\b", fields[0])) > 10
                or len(re.findall(r"\b[\w'-]+\b", fields[1])) > 9
                or any(re.search(r"[\u3400-\u9fff]", value) for value in fields[:2])):
            continue
        accepted.append({**row, "topic_type": topic_type, "title": row["on_screen_text"],
                         "opening_line": row["voiceover"], "first_three_seconds": row["first_shot"],
                         "payoff": event.get("angle_en") or event.get("angle") or "Explain the cited player decision."})
    if not accepted:
        raise ValueError("No hook passed evidence, English, and length checks")
    review = chat(
        'Independently review each English short-video opening against only its specifically cited source posts. '
        'Reject unsupported facts, release status, reward or deadline claims, invented opposition, and a first shot '
        'that cannot be made from official footage, user-owned footage, or original text. '
        'Check that the proposed storyboard can answer the opening. '
        'Return JSON {"reviews":[{"pattern_id":"","supported":true,"reason":""}]}.',
        {"topic": event.get("title_zh") or event.get("title"), "evidence": evidence, "hooks": accepted})
    decisions = {row.get("pattern_id"): row.get("supported") is True
                 for row in review.get("reviews", []) if isinstance(row, dict)}
    accepted = [row for row in accepted if decisions.get(row["pattern_id"]) is True]
    if not accepted:
        raise ValueError("No opening passed the independent evidence check")
    return accepted


def selected_preset(game, references, prefer_preset=False, *, selected=None):
    return selected if selected and (prefer_preset or not references) else None
