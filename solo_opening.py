import re


def solo_openings(event, topic_type):
    evidence_ids = [row["id"] for row in event.get("evidence", []) if row.get("id") is not None]
    if not evidence_ids:
        return []
    if topic_type == "character" or (topic_type == "debate" and re.search(
            r"角色|character", f"{event.get('title', '')} {event.get('title_zh', '')}", re.I)):
        shot = "Record one character moving into an attack in an already unlocked area."
        return [{
            "pattern_id": "character-action-showcase", "topic_type": "character",
            "source_kind": "editorial_default", "structure_label": "角色动作展示",
            "on_screen_text": "Solo showcase", "title": "Solo showcase",
            "voiceover": "Watch the transition into the attack.",
            "opening_line": "Watch the transition into the attack.",
            "first_shot": shot, "first_three_seconds": shot,
            "on_screen_text_zh": "单角色动作展示", "voiceover_zh": "看移动怎么衔接攻击。",
            "first_shot_zh": "在已解锁区域，只录这个角色从移动到出手的连续画面。",
            "evidence_ids": evidence_ids[:1],
            "payoff": "Use only this character in an unlocked area. Show movement and attacks without teammates or specific maps.",
        }]
    return []
