"""Shared creator brief checks without UI or video import dependencies."""
import re


def brief_violations(scenes, brief):
    request = (brief.get("footage") or "").casefold()
    if not re.search(r"不要.{0,6}(?:战斗|打斗|打怪|攻击|伤害)|不拍.{0,6}(?:战斗|打斗|打怪|攻击|伤害)|"
                     r"(?:no|without|avoid)\s+(?:combat|fighting|battles?|attacks?|damage)", request):
        return []
    forbidden = re.compile(r"\b(?:combat|fight(?:ing)?|battle|attack|damage|dps|weapon|enemy|enemies|"
                           r"boss|team|build|burst|shoot|arrow|bow)\b|战斗|打斗|打怪|攻击|伤害|配队|武器|射箭|爆发", re.I)
    return [f"Shot {index} contradicts the no-combat brief" for index, scene in enumerate(scenes, 1)
            if forbidden.search(" ".join(str(scene.get(k, "")) for k in
                                         ("narration", "subtitle", "visual", "purpose", "card_title")))]
