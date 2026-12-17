"""Evidence-bound hook patterns shared by both games."""
import copy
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
            ("map", "地图画面", "A new Christmas public map", "Watch the snowy market light up.",
             "Record the snowy market in the Christmas public map after it opens.",
             "新的圣诞公共地图", "看雪中的集市亮起灯光。", "地图开放后录制圣诞公共地图中的雪景集市。", [-20261217, -20261218]),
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
    if topic_type == "reward":
        return []
    subject, subject_zh = hook_subject(game, event)
    variants = {
        "pull": [
            ("decision", "抽卡决策", "Pull or save?", "What does this banner offer?", "Character name beside a cited banner or original text card"),
            ("value", "资源价值", "Worth your pulls?", "Here's what to check before deciding.", "A cited character detail beside a pull-currency graphic"),
            ("question", "玩家疑问", "Before you pull", "What are players asking about this character?", "An attributed player question on an original text card"),
        ],
        "change": [
            ("impact", "影响提问", "What changed?", "How could this affect your next match?", "A cited update notice beside original gameplay labels"),
            ("source", "公告核查", "Check the update", "What does the official notice actually say?", "Highlighted text from a cited update notice"),
            ("decision", "行动提示", "Before you play", "Which update detail should you check first?", "One cited update detail as an original text graphic"),
        ],
        "story": [
            ("question", "剧情提问", "The in-game story", "What actually happens in-game?", "A cited in-game scene or an original title card"),
            ("detail", "细节悬念", "One story detail", "Did you catch this moment?", "A cited scene detail enlarged on screen"),
            ("source", "证据拆解", "What the story shows", "Let's separate what we see from guesses.", "Two original text cards: shown and unconfirmed"),
        ],
        "reward": [
            ("claim", "领取方式", "What can you claim?", "Where do you find the official details?", "A cited reward notice or original text card"),
            ("check", "条件核查", "Check the reward", "What do the claim conditions say?", "Highlighted conditions from a cited notice"),
            ("value", "福利盘点", "Reward roundup", "Which listed reward matters to you?", "Cited reward names on an original text graphic"),
        ],
        "debate": [
            ("question", "争议提问", "The player question", "What are people actually discussing?", "An attributed player comment as an original text card"),
            ("context", "原话还原", "Read the discussion", "What's the context behind this comment?", "A cited comment with its surrounding source context"),
            ("evidence", "证据核查", "Claim or fact?", "Which points can we verify?", "Original text cards separating cited claims from verified details"),
        ],
        "other": [
            ("question", "核心提问", "The key question", "Why does this matter to players?", "A cited source excerpt as an original text card"),
            ("context", "背景速览", "What happened?", "Here's the context from the source.", "A cited source excerpt with a simple timeline graphic"),
            ("evidence", "原帖拆解", "From the source", "What does the original post actually show?", "One highlighted passage from a cited source"),
        ],
    }
    if game == "identityv" and event.get("recommendation_family") == "identityv:分歧点" and topic_type == "story":
        variants["story"] = [
            ("question", "剧情提问", "The in-game story", "What actually happens in-game?", "Original title card naming Point of Divergence"),
            ("detail", "细节悬念", "A story detail", "Which moment deserves a closer look?", "A cited in-game scene or attributed player quote"),
            ("source", "证据拆解", "Story or speculation?", "Let's check what the game actually shows.", "Two original text cards: in-game evidence and unconfirmed claims"),
        ]
    translations = {
        "pull": {
            "decision": ("抽还是攒？", "这个卡池能带来什么？", "角色名称与有出处的卡池画面或原创文字卡并排"),
            "value": ("值得投入抽卡资源吗？", "决定之前，先看哪些信息？", "有出处的角色细节与抽卡资源图示并排"),
            "question": ("抽卡之前", "玩家对这个角色有哪些疑问？", "用原创文字卡展示注明来源的玩家提问"),
        },
        "change": {
            "impact": ("改了什么？", "这可能怎样影响下一局？", "有出处的更新公告与原创玩法标注并排"),
            "source": ("核对更新内容", "官方公告到底写了什么？", "突出显示有出处的更新公告文字"),
            "decision": ("开玩之前", "应该先看哪项更新细节？", "用原创文字卡展示一项有出处的更新细节"),
        },
        "story": {
            "question": ("游戏内剧情", "游戏里究竟发生了什么？", "有出处的游戏内画面或原创标题卡"),
            "detail": ("一个剧情细节", "你注意到这个瞬间了吗？", "放大展示有出处的剧情画面细节"),
            "source": ("剧情实际呈现了什么？", "把已呈现的内容和猜测分开看。", "两张原创文字卡：已呈现内容与未经证实的猜测"),
        },
        "reward": {
            "claim": ("可以领什么？", "官方的领取详情在哪里？", "有出处的奖励公告或原创文字卡"),
            "check": ("核对奖励", "领取条件具体怎么写？", "突出显示有出处的公告领取条件"),
            "value": ("奖励速览", "列出的奖励里你最关注哪项？", "用原创文字卡展示有出处的奖励名称"),
        },
        "debate": {
            "question": ("玩家在问什么？", "大家实际在讨论什么？", "用原创文字卡展示注明来源的玩家评论"),
            "context": ("看清讨论原话", "这条评论的上下文是什么？", "有出处的评论及其上下文"),
            "evidence": ("说法还是事实？", "哪些观点能核实？", "原创文字卡区分有出处的说法与已核实细节"),
        },
        "other": {
            "question": ("关键问题", "这件事与玩家有什么关系？", "用原创文字卡展示有出处的原文摘录"),
            "context": ("发生了什么？", "先看原文交代的背景。", "有出处的原文摘录与简明时间线"),
            "evidence": ("从原文出发", "原帖到底展示了什么？", "突出显示有出处的原文段落"),
        },
    }
    if game == "identityv" and event.get("recommendation_family") == "identityv:分歧点" and topic_type == "story":
        translations["story"] = {
            "question": ("游戏内剧情", "游戏里究竟发生了什么？", "写明《分歧点》的原创标题卡"),
            "detail": ("一个剧情细节", "哪个瞬间值得仔细看？", "有出处的游戏内画面或注明来源的玩家原话"),
            "source": ("剧情还是猜测？", "核对游戏里实际呈现的内容。", "两张原创文字卡：游戏内证据与未经证实的说法"),
        }
    hooks = []
    for ident, label, screen_end, voice_end, shot in variants[topic_type]:
        screen_zh, voice_zh, shot_zh = translations[topic_type][ident]
        screen = f"{subject}: {screen_end}"
        named_voice = f"{subject}: {voice_end}"
        voice = voice_end if topic_type == "story" or len(named_voice.split()) > 9 else named_voice
        if voice == named_voice:
            voice_zh = f"{subject_zh}：{voice_zh}"
        hooks.append({"pattern_id": f"default-{topic_type}-{ident}", "structure_label": label,
                      "topic_type": topic_type, "on_screen_text": screen, "voiceover": voice,
                      "first_shot": shot, "on_screen_text_zh": f"{subject_zh}：{screen_zh}",
                      "voiceover_zh": voice_zh, "first_shot_zh": shot_zh,
                      "evidence_ids": evidence_ids, "title": screen,
                      "opening_line": voice, "first_three_seconds": shot,
                      "payoff": event.get("angle") or "Explain the cited player question.",
                      "meaning_zh": f"{subject_zh} · {label}", "source_kind": "editorial_default"})
    return hooks


def infer_type(event):
    lane = str(event.get("editorial_lane") or event.get("lane") or "").lower()
    title = f"{event.get('title', '')} {event.get('title_zh', '')} {event.get('angle', '')} {event.get('angle_zh', '')}".lower()
    if lane == "decision" or re.search(r"抽卡|卡池|原石|pull|banner|primogem", title):
        return "pull"
    if re.search(r"补偿|奖励|福利|兑换码|圣诞活动|christmas event|reward|redeem|free", title):
        return "reward"
    if lane == "story" or re.search(r"剧情|预告|主线|魔神任务|cg|story|trailer", title):
        return "story"
    if lane == "balance" or re.search(r"改动|调整|加强|削弱|change|patch|buff|nerf", title):
        return "change"
    if re.search(r"争议|分歧|讨论|反馈|debate|controvers", title):
        return "debate"
    return "other"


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
    evidence = [{"id": row["id"], "quote": row.get("quote") or row.get("text", ""), "url": row.get("url", "")}
                for row in event.get("evidence", []) if row.get("id") is not None][:20]
    if not evidence:
        raise ValueError("Hook generation requires cited source posts")
    patterns = [{"id": ident, **HOOK_MECHANISMS[ident]} for ident in MECHANISMS_BY_TYPE[topic_type]]
    result = chat(
        'Write opening proposals for an English short about the approved game topic. Use only supplied posts for facts. '
        'Choose up to three distinct applicable mechanisms. Check applies_when against evidence before writing. '
        'Fill slots only from cited evidence and rewrite naturally: preserve the mechanism, not a fixed sentence. '
        'Return one item for every supplied mechanism, even when skipped. Use skipped_reason_zh '
        'to explain in Simplified Chinese which specific evidence slot is missing. '
        'For applicable mechanisms return: pattern_id, on_screen_text, voiceover, first_shot, '
        'on_screen_text_zh, voiceover_zh, first_shot_zh, evidence_ids, skipped_reason. '
        'The three _zh fields must be faithful Simplified Chinese translations of the matching English fields. '
        'Both English text fields must be at most 10 words and name a concrete person, event, decision, or change. '
        'The on-screen text identifies the topic while voiceover adds a complementary question or payoff; do not repeat identical wording. '
        'Do not invent release status, rewards, dates, counts, official claims, or opposing sides. '
        'If evidence cannot fill a mechanism, set skipped_reason and leave text blank. '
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
        if not isinstance(ids, list) or not ids or any(type(ident) is not int or ident not in allowed for ident in ids):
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
        if decision.get("supported") is True:
            reviewed.append(row)
        else:
            failures.append({"pattern_id": row["pattern_id"], "stage": "review",
                             "reason": decision.get("reason_zh") or "独立核查未确认该句与引文相符。"})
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
