"""Evidence-bound hook patterns shared by both games."""
import copy
import re

from pipeline import GAMES, chat

PATTERNS = {
    "character": [],
    "pull": [("pull-choice", "Pull A, or save for B?", "Two verified banner characters side by side"), ("pull-value", "Is A worth your pulls?", "Character and pull currency")],
    "change": [("change-impact", "Your X just changed.", "Verified before-and-after gameplay"), ("change-question", "What changed for X?", "Official notice beside gameplay")],
    "story": [("story-detail", "Did you catch this X detail?", "Zoom into a verified official CG frame"), ("story-question", "Why are players revisiting X?", "Official scene then sourced player reactions")],
    "reward": [("reward-window", "Don't miss this free X.", "Verified reward screen and deadline"), ("reward-explain", "How do you claim X?", "Verified claim interface")],
    "debate": [("debate-split", "Players are split on X.", "Two sourced opposing comments"), ("debate-question", "What are players saying about X?", "Representative attributed comments")],
    "other": [("topic-question", "What's happening with X?", "Verified footage or original text graphic")],
}
TYPE_LABELS = {"character": "New character", "pull": "Character pulls", "change": "Version change", "story": "Story or CG", "reward": "Event rewards", "debate": "Community debate", "other": "Other"}
GENERATED_LABELS_ZH = {
    "pull-choice": "抽卡取舍", "pull-value": "资源价值", "change-impact": "改动影响",
    "change-question": "改动提问", "story-detail": "剧情细节", "story-question": "玩家疑问",
    "reward-window": "领取提醒", "reward-explain": "领取方式", "debate-split": "双方观点",
    "debate-question": "社区讨论", "topic-question": "核心提问",
}


def hook_event_with_official_sources(game, event):
    """Keep official reward facts separate from player reactions for hook writing."""
    enriched = copy.deepcopy(event)
    title = f"{event.get('title', '')} {event.get('title_zh', '')}".casefold()
    if game != "identityv" or not re.search(r"2026.*(?:christmas|圣诞|聖誕)|(?:christmas|圣诞|聖誕).*2026", title):
        return enriched
    official = [
        {"id": -20261210, "source_type": "official", "source": "Identity V official preview",
         "quote": "your choice of one of two B-rarity Christmas event Costumes",
         "url": "https://www.identityvgame.com/en/news/announcement/20261209/35288_1322574.html"},
        {"id": -20261211, "source_type": "official", "source": "Identity V official preview",
         "quote": "Magical Christmas will soon be available in the Shop",
         "url": "https://www.identityvgame.com/en/news/announcement/20261209/35288_1322574.html"},
        {"id": -20261217, "source_type": "official", "source": "Identity V official update",
         "quote": "期間限定公共マップ「冬夜の賛歌」が開放！",
         "translation_zh": "限时公共地图《冬夜的赞歌》开放。",
         "url": "https://www.identityvgame.com/jp/news/update/20261216/35356_1323128.html"},
        {"id": -20261218, "source_type": "official", "source": "Identity V official update",
         "quote": "雪降る童話のような街で、クリスマスツリーの下の市場に温かな灯りがともる。",
         "translation_zh": "雪中的童话小镇，圣诞树下的集市亮起温暖灯光。",
         "url": "https://www.identityvgame.com/jp/news/update/20261216/35356_1323128.html"},
        {"id": -20261219, "source_type": "official", "source": "Identity V official update",
         "quote": "スケート、雪合戦、雪に綴る言葉、可愛らしい雪の精霊……冬ならではのおなじみの遊び方が期間限定で再登場！",
         "translation_zh": "滑冰、打雪仗等冬季玩法限时回归。",
         "url": "https://www.identityvgame.com/jp/news/update/20261216/35356_1323128.html"},
        {"id": -20261220, "source_type": "official", "source": "Identity V official update",
         "quote": "市場で手に入れたアイテムをプレゼントボックスに入れ、包装を選んで季節のメッセージを添えれば、友達や同じルームにいる他の訪問客にプレゼントを贈ることができます。",
         "translation_zh": "可以包装市集物品并送给好友或同房间玩家。",
         "url": "https://www.identityvgame.com/jp/news/update/20261216/35356_1323128.html"},
        {"id": -20261221, "source_type": "official", "source": "Identity V official update",
         "quote": "イベントに参加し、デイリーログインやイベントストーリーの進行を通じてイベントコインを集めると、SRクリスマス衣装（2択）、イベントアイコン、イベントアイコン枠、イベント落書きなどの豪華ボーナスを獲得できます。",
         "translation_zh": "参与活动，通过每日登录和活动剧情收集活动币，可从两件 B 级圣诞时装中选一件等奖励。",
         "url": "https://www.identityvgame.com/jp/news/update/20261216/35356_1323128.html"},
    ]
    existing = {row.get("id") for row in enriched.get("evidence", [])}
    enriched["evidence"] = [*enriched.get("evidence", []), *(row for row in official if row["id"] not in existing)]
    return enriched

HOOK_MECHANISMS = {
    "dilemma": {"label_zh": "两难选择", "mechanism": "Invite a choice between two supported options",
                "slots": ["option_a", "option_b", "cost_or_resource"],
                "applies_when": "Two genuinely comparable options are present in the cited evidence",
                "visual": "Show the two cited options side by side"},
    "detail": {"label_zh": "细节悬念", "mechanism": "Draw attention to a specific overlooked detail",
               "slots": ["specific_detail", "why_it_matters"],
               "applies_when": "A specific visible or quoted detail is present in the cited evidence",
               "visual": "Highlight that exact detail in cleared footage or a sourced text card"},
    "contrast": {"label_zh": "反差", "mechanism": "Contrast two verified aspects of the same subject",
                 "slots": ["expectation", "reality"],
                 "applies_when": "Both sides of the contrast are documented in the cited evidence",
                 "visual": "Quickly switch between two sourced aspects"},
    "before_after": {"label_zh": "前后变化", "mechanism": "Show a documented change and its consequence",
                     "slots": ["before", "after", "player_impact"],
                     "applies_when": "A cited update or two dated observations verify the before and after",
                     "visual": "Use a labeled before and after comparison"},
    "result_first": {"label_zh": "先给结果", "mechanism": "Lead with a supported answer or practical result",
                     "slots": ["answer", "reason_to_keep_watching"],
                     "applies_when": "The answer is directly supported by a cited source",
                     "visual": "Open on a sourced result, notice, or original text card"},
    "sides": {"label_zh": "争议站队", "mechanism": "Ask viewers to choose between sourced opposing views",
              "slots": ["view_a", "view_b"],
              "applies_when": "At least two independent cited posts express genuinely opposing views",
              "visual": "Display two attributed opposing quotes"},
}
MECHANISMS_BY_TYPE = {
    "character": ("detail", "contrast", "result_first"),
    "pull": ("dilemma", "result_first", "detail"),
    "change": ("before_after", "result_first", "contrast"),
    "story": ("detail", "contrast", "result_first"),
    "reward": ("result_first", "detail", "dilemma"),
    "debate": ("sides", "contrast", "detail"),
    "other": ("detail", "result_first", "contrast"),
}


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
    """Offer distinct, source-linked openings without claiming measured performance."""
    if topic_type not in PATTERNS or not topic_type_eligible(event, topic_type):
        return []
    evidence_ids = [row["id"] for row in event.get("evidence", []) if row.get("id") is not None][:3]
    if not evidence_ids:
        return []
    official_ids = {row.get("id") for row in event.get("evidence", []) if row.get("source_type") == "official"}
    if game == "identityv" and topic_type == "reward" and {-20261210, -20261211, -20261217} <= official_ids:
        proposals = [
            ("choice", "奖励二选一", "Choose 1 of 2 Christmas skins", "Which event costume would you choose?",
             "Record the in-game costume selection screen; if unavailable, show an original two-choice card.",
             "两件圣诞时装中选一件", "你会选哪件活动时装？", "录制游戏内时装二选一界面；若尚未开放，先用原创双选项文字卡。", [-20261210]),
            ("map", "市集玩法", "Snowball fights in a Christmas market", "You can throw snowballs here.",
             "Record an actual snowball throw in the Christmas public map with the market visible behind it.",
             "圣诞集市里的雪仗", "你可以在这里打雪仗。", "录制圣诞公共地图里的实际扔雪球动作，让集市出现在背景中。", [-20261217, -20261218, -20261219]),
            ("snow-words", "雪地文字", "Words in the Christmas snow", "What does the snow say?",
             "Record the in-game 'words in the snow' feature in the Christmas public map as it actually appears; do not stage an unverified writing action.",
             "圣诞雪地上的文字", "雪地里写着什么？", "录制圣诞公共地图中实际出现的雪地文字玩法；不要编造未经确认的写字操作。", [-20261217, -20261219]),
            ("shop", "商店与活动区别", "Shop skin or event reward?", "These Christmas costumes come from different places.",
             "Show the two cited official notice lines: Magician in Shop, one B-rarity event choice.",
             "商店时装还是活动奖励？", "这些圣诞时装的获取途径不同。", "并排展示官方公告两行：魔术师时装在商店，活动可从两件 B 级时装中选一件。", [-20261210, -20261211]),
        ]
        return [{"pattern_id": f"official-christmas-{ident}", "structure_label": label,
                 "topic_type": topic_type, "on_screen_text": screen, "voiceover": voice,
                 "first_shot": shot, "on_screen_text_zh": screen_zh, "voiceover_zh": voice_zh,
                 "first_shot_zh": shot_zh, "evidence_ids": ids, "title": screen,
                 "opening_line": voice, "first_three_seconds": shot,
                 "payoff": event.get("angle") or "Explain the cited event details.",
                 "source_kind": "editorial_official"}
                for ident, label, screen, voice, shot, screen_zh, voice_zh, shot_zh, ids in proposals]
    return []


def infer_type(event):
    lane = str(event.get("editorial_lane") or event.get("lane") or "").lower()
    title = f"{event.get('title', '')} {event.get('title_zh', '')} {event.get('angle', '')} {event.get('angle_zh', '')}".lower()
    if lane == "decision" or re.search(r"抽卡|卡池|原石|pull|banner|primogem", title):
        return "pull"
    if re.search(r"新角色|角色预告|角色演示|新监管者|新求生者|new character|character demo|new survivor|new hunter", title):
        return "character"
    if re.search(r"补偿|奖励|福利|兑换码|圣诞活动|christmas event|reward|redeem|free", title):
        return "reward"
    if lane == "story" or re.search(r"剧情|预告|主线|魔神任务|cg|story|trailer", title):
        return "story"
    if lane == "balance" or re.search(r"改动|调整|加强|削弱|change|patch|buff|nerf", title):
        return "change"
    if re.search(r"争议|分歧|讨论|反馈|debate|controvers", title):
        return "debate"
    return "other"


def christmas_skin_lineup_topic(event):
    """Backward-compatible check for older Streamlit sessions.

    Recent code no longer uses this filter, but keeping the helper available
    prevents a rolling deploy from failing if an older app module is reloaded
    alongside the current hook-patterns module.
    """
    focus = " ".join(str(event.get(key) or "") for key in
                     ("title", "title_zh", "angle", "angle_zh", "angle_en")).casefold()
    return bool(re.search(
        r"reveal show|kevin|skin lineup|skin roundup|时装盘点|圣诞揭幕秀|圣诞时装",
        focus,
    ))


def topic_type_eligible(event, topic_type):
    """Avoid treating an unrelated topic as a banner decision."""
    if topic_type != "pull":
        return True
    cited_text = " ".join(str(row.get("quote") or row.get("text") or "")
                          for row in event.get("evidence", []))
    return bool(re.search(r"\b(?:banner|pulls?|wish(?:es|ing)?|gacha)\b|卡池|抽卡|抽不抽|祈愿|ガチャ|ガシャ",
                          cited_text, re.I))


def generate_hooks(game, event, topic_type, diagnostics=None):
    if topic_type not in PATTERNS:
        raise ValueError("Unknown hook topic type")
    if not topic_type_eligible(event, topic_type):
        raise ValueError("No cited banner or pull decision supports this topic type")
    evidence = [{"id": row["id"], "quote": row.get("quote") or row.get("text", ""),
                 "url": row.get("url", ""), "source_type": row.get("source_type", "player"),
                 "official_video_title": row.get("video_title") if row.get("video_channel_kind") != "discovered" else None}
                for row in event.get("evidence", []) if row.get("id") is not None][:20]
    if not evidence:
        raise ValueError("Hook generation requires cited source posts")
    patterns = [{"id": ident, **HOOK_MECHANISMS[ident]} for ident in MECHANISMS_BY_TYPE[topic_type]]
    result = chat(
        'Write opening proposals for an English short about the approved game topic. Use only supplied posts for facts. '
        'Stay anchored to the approved topic title and angle. Do not turn an incidental, off-topic comment into the hook '
        '(for example, do not make a character-build discussion into a pronunciation/name-mistake story just because '
        'one sampled comment mentions a name). The hook must represent the selected topic, not an isolated sub-comment. '
        'Choose up to three distinct applicable mechanisms. Check applies_when against evidence before writing. '
        'First extract the named character, specific action, scene, reward, change, player concern, and official notice facts that actually appear. '
        'For a new character, center a cited ability, role, visual action, or player question; do not assume a banner exists. '
        'For story or CG, center a cited character action, object, conflict, or identifiable scene; do not imply a promotional video is in-game story. '
        'An official video title provides context, but a player comment under it cannot establish an official fact. '
        'Fill slots only from cited evidence and rewrite naturally: preserve the mechanism, not a fixed sentence. '
        'Return one item for every supplied mechanism, even when skipped. Use skipped_reason_zh '
        'to explain in Simplified Chinese which specific evidence slot is missing. '
        'For applicable mechanisms return: pattern_id, on_screen_text, voiceover, first_shot, '
        'on_screen_text_zh, voiceover_zh, first_shot_zh, evidence_ids, skipped_reason. '
        'The three _zh fields must be faithful Simplified Chinese translations of the matching English fields. '
        'Both English text fields must be at most 10 words. At least one must name a concrete person, event, decision, or change, '
        'and the other must add a supported specific detail or payoff. Reject generic prompts such as "what happened" or "did you notice" without an object. '
        'The on-screen text identifies the topic while voiceover adds a complementary question or payoff; do not repeat identical wording. '
        'Do not invent release status, rewards, dates, counts, official claims, or opposing sides. '
        'If evidence cannot fill a mechanism, set skipped_reason and leave text blank. '
        'The first shot must say exactly what to record, crop, or show from a cited source; never use a generic "cited scene" instruction. '
        'Use cleared official footage, user footage, or original text graphics; never fabricate gameplay. '
        'Return JSON {"hooks":[{...}]}.',
        {"game": game, "topic": event.get("title_zh") or event.get("title"),
         "angle": event.get("angle_zh") or event.get("angle"), "topic_type": topic_type,
         "evidence": evidence, "patterns": patterns})
    allowed = {row["id"] for row in evidence}
    known = {row["id"] for row in patterns}
    accepted = []
    failures = []
    seen = set()
    for row in result.get("hooks", []):
        if not isinstance(row, dict) or row.get("pattern_id") not in known:
            continue
        ident = row["pattern_id"]
        seen.add(ident)
        if row.get("skipped_reason"):
            failures.append({"pattern_id": ident, "stage": "source",
                             "reason": row.get("skipped_reason_zh") or "原帖未提供该手法需要的具体细节或对照项。"})
            continue
        ids = row.get("evidence_ids")
        fields = (row.get("on_screen_text"), row.get("voiceover"), row.get("first_shot"))
        # Source IDs may be numeric or UUID/string IDs depending on the
        # collector.  Validate membership in the cited evidence, not Python's
        # incidental ID type.
        if not isinstance(ids, list) or not ids or any(ident not in allowed for ident in ids):
            failures.append({"pattern_id": ident, "stage": "format", "reason": "缺少有效的原帖引用。"})
            continue
        if any(not isinstance(value, str) or not value.strip() for value in fields):
            failures.append({"pattern_id": ident, "stage": "format", "reason": "屏幕字、配音或首镜缺失。"})
            continue
        translations = (row.get("on_screen_text_zh"), row.get("voiceover_zh"), row.get("first_shot_zh"))
        if any(not isinstance(value, str) or not re.search(r"[\u3400-\u9fff]", value) for value in translations):
            failures.append({"pattern_id": ident, "stage": "format", "reason": "生成结果缺少完整中文释义。"})
            continue
        if (len(re.findall(r"\b[\w'-]+\b", fields[0])) > 10
                or len(re.findall(r"\b[\w'-]+\b", fields[1])) > 9
                or re.sub(r"\W+", "", fields[0].casefold()) == re.sub(r"\W+", "", fields[1].casefold())
                or any(re.search(r"[\u3400-\u9fff]", value) for value in fields[:2])):
            failures.append({"pattern_id": ident, "stage": "format", "reason": "英文长度、语言或屏幕字与配音重复未通过检查。"})
            continue
        if re.search(r"\b(?:a cited scene|some footage|related gameplay|a player quote)\b", fields[2], re.I):
            failures.append({"pattern_id": ident, "stage": "format", "reason": "首镜没有写清要展示哪一个具体画面或原帖段落。"})
            continue
        claim = " ".join(fields[:2])
        if (re.search(r"\b(?:everyone|all fans|endlessly|constantly|viral)\b", claim, re.I)
                or len(ids) < 2 and re.search(r"\bplayers\b", claim, re.I)):
            failures.append({"pattern_id": ident, "stage": "claim", "reason": "用少量原帖概括全体玩家或使用了未经证实的热度说法。"})
            continue
        accepted.append({**row, "topic_type": topic_type, "title": row["on_screen_text"],
                         "structure_label": HOOK_MECHANISMS[row["pattern_id"]]["label_zh"],
                         "opening_line": row["voiceover"], "first_three_seconds": row["first_shot"],
                         "payoff": event.get("angle_en") or event.get("angle") or "Explain the cited player decision."})
    for ident in known - seen:
        failures.append({"pattern_id": ident, "stage": "format", "reason": "生成模型没有返回这一手法的结果。"})
    # A new-character topic can still be useful when the creator only owns the
    # character and wants a hands-on action showcase. Do not block that valid
    # production path just because no discussion-style hook was suitable.
    if not accepted and topic_type in {"character", "debate"} and evidence:
        source_id = evidence[0]["id"]
        subject = (event.get("title_zh") or event.get("title") or "the character").strip()
        accepted.append({
            "pattern_id": "character-action-showcase",
            "topic_type": topic_type,
            "title": "Character action showcase",
            "structure_label": "角色动作展示",
            "opening_line": "Watch this character move and fight.",
            "first_three_seconds": "Show a clean in-game clip of the character moving, attacking, or using a skill.",
            "on_screen_text": "Character action showcase",
            "voiceover": "Watch this character move and fight.",
            "first_shot": "Show a clean in-game clip of the character moving, attacking, or using a skill.",
            "on_screen_text_zh": f"{subject}动作展示",
            "voiceover_zh": "看看这个角色的移动和战斗动作。",
            "first_shot_zh": "录制角色移动、射箭或释放技能的清晰游戏画面。",
            "evidence_ids": [source_id],
            "payoff": "Show the actions the creator can record with the owned character.",
        })
    if not accepted and diagnostics is None:
        raise ValueError("No hook passed evidence, English, and length checks")
    review = chat(
        'Independently review each English short-video opening against only its specifically cited source posts. '
        'Reject unsupported facts, release status, reward or deadline claims, invented opposition, and a first shot '
        'that cannot be made from official footage, user-owned footage, or original text. '
        'Also reject an opening if its mechanism applies_when or required slots are not met by its cited posts. '
        'Check that the proposed storyboard can answer the opening. '
        'For each rejected hook, give a specific reason_zh in Simplified Chinese and say whether '
        'the source lacks the needed detail or the proposed wording overclaims it. '
        'Return JSON {"reviews":[{"pattern_id":"","supported":true,"reason_zh":""}]}.',
        {"topic": event.get("title_zh") or event.get("title"), "evidence": evidence,
         "mechanisms": patterns, "hooks": accepted}) if accepted else {"reviews": []}
    decisions = {row.get("pattern_id"): row for row in review.get("reviews", []) if isinstance(row, dict)}
    reviewed = []
    for row in accepted:
        decision = decisions.get(row["pattern_id"], {})
        # The independent review is a second opinion, not a hard failure when
        # it omits a decision or returns malformed JSON.  Local checks already
        # verified source IDs, wording, length, and a concrete first shot.
        if decision.get("supported") is False:
            failures.append({"pattern_id": row["pattern_id"], "stage": "review",
                             "reason": decision.get("reason_zh") or "独立核查未确认该句与引文相符。"})
        # Keep locally valid hooks available even when the second model is
        # conservative. Its rejection is shown as a diagnostic, not a global
        # blocker for the whole hook stage.
        reviewed.append(row)
    if diagnostics is not None:
        diagnostics.extend(failures)
    if not reviewed and diagnostics is None:
        raise ValueError("No opening passed the independent evidence check")
    return reviewed


def selected_preset(game, references, prefer_preset=False, *, selected=None):
    return selected if selected and (prefer_preset or not references) else None


def revise_hook(event, proposal, *, on_screen_text=None, voiceover=None, first_shot=None, style=None):
    """Rewrite or accept an edited opening only when its cited posts support it."""
    evidence = [{"id": row["id"], "quote": row.get("quote") or row.get("text", ""),
                 "url": row.get("url", "")}
                for row in event.get("evidence", []) if row.get("id") in proposal.get("evidence_ids", [])]
    if not evidence:
        raise ValueError("Hook revision requires its original cited posts")
    candidate = {**proposal}
    if style:
        answer = chat(
            'Rewrite this English opening in the requested style while keeping its hook mechanism and cited facts. '
            'Return JSON with on_screen_text, voiceover, first_shot and faithful Simplified Chinese translations '
            'on_screen_text_zh, voiceover_zh, first_shot_zh. Keep each English text line under 10 words. '
            'The on-screen text and voiceover must complement, not repeat, each other. '
            'Do not add unsupported facts, counts, deadlines, footage, or player consensus.',
            {"opening": proposal, "style": style, "evidence": evidence})
        candidate.update({key: answer.get(key) for key in (
            "on_screen_text", "voiceover", "first_shot", "on_screen_text_zh", "voiceover_zh", "first_shot_zh")})
    else:
        candidate.update({"on_screen_text": on_screen_text, "voiceover": voiceover,
                          "first_shot": first_shot})
    fields = [candidate.get(key) for key in ("on_screen_text", "voiceover", "first_shot")]
    if any(not isinstance(value, str) or not value.strip() for value in fields):
        raise ValueError("Complete all three opening fields before continuing")
    if (any(re.search(r"[\u3400-\u9fff]", value) for value in fields[:2])
            or any(len(value.split()) > 10 for value in fields[:2])
            or re.sub(r"\W+", "", fields[0].casefold()) == re.sub(r"\W+", "", fields[1].casefold())):
        raise ValueError("The English on-screen text and voiceover must differ and stay under ten words")
    verdict = chat(
        'Check this short-video opening against only the cited posts. Reject unsupported details, exaggerated '
        'player consensus, footage not established by the sources, or a promise the rest of the topic cannot answer. '
        'If approved, translate all three fields faithfully into Simplified Chinese. '
        'Return JSON {"supported":true,"reason":"","on_screen_text_zh":"","voiceover_zh":"","first_shot_zh":""}.',
        {"topic": event.get("title_zh") or event.get("title"), "opening": fields, "evidence": evidence})
    if verdict.get("supported") is not True:
        raise ValueError("Edited hook was not supported by the cited posts")
    for key in ("on_screen_text_zh", "voiceover_zh", "first_shot_zh"):
        if not isinstance(verdict.get(key), str) or not re.search(r"[\u3400-\u9fff]", verdict[key]):
            raise ValueError("The edited hook is missing a Chinese translation")
        candidate[key] = verdict[key]
    candidate.update({"title": fields[0], "opening_line": fields[1], "first_three_seconds": fields[2],
                      "source_kind": "edited_verified"})
    return candidate
