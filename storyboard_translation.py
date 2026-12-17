"""Read-only Chinese viewing layer for an English production storyboard."""
import re

from pipeline import chat


def translate_scenes(scenes):
    source = [{"scene": scene["scene"], "narration": scene["narration"],
               "subtitle": scene["subtitle"], "visual": scene["visual"],
               "purpose": scene.get("purpose", "")} for scene in scenes]
    result = chat(
        "Translate this English storyboard into clear Simplified Chinese for an editor. "
        "Translate each field faithfully; preserve character names and uncertainty, and add no facts. "
        "The Chinese is only a viewing aid. Keep the scene numbers unchanged. "
        'Return JSON {"scenes":[{"scene":1,"narration_zh":"","subtitle_zh":"",'
        '"visual_zh":"","purpose_zh":""}]}.',
        {"scenes": source},
    )
    rows = result.get("scenes") if isinstance(result, dict) else None
    by_scene = {row.get("scene"): row for row in rows or [] if isinstance(row, dict)}
    translated = {item["scene"]: dict(by_scene.get(item["scene"]) or {}) for item in source}
    missing = []
    for original in source:
        row = translated[original["scene"]]
        for field in ("narration", "subtitle", "visual", "purpose"):
            if not original[field]:
                row[f"{field}_zh"] = ""
                continue
            value = row.get(f"{field}_zh")
            if not isinstance(value, str) or not re.search(r"[\u3400-\u9fff]", value):
                missing.append({"scene": original["scene"], "field": field,
                                "english": original[field]})
    if missing:
        try:
            retry = chat(
                "Translate only the listed missing fields into Simplified Chinese. "
                "Preserve names and factual uncertainty. Every translation must contain Chinese words. "
                'Return JSON {"translations":[{"scene":1,"field":"narration","zh":"..."}]}.',
                {"missing": missing},
            )
        except (ValueError, KeyError, TypeError, OSError):
            retry = {}
        missing_keys = {(row["scene"], row["field"]) for row in missing}
        for item in retry.get("translations", []) if isinstance(retry, dict) else []:
            if not isinstance(item, dict):
                continue
            if (item.get("scene"), item.get("field")) not in missing_keys:
                continue
            value = item.get("zh")
            if isinstance(value, str) and re.search(r"[\u3400-\u9fff]", value):
                translated[item["scene"]][f"{item['field']}_zh"] = value
    for item in missing:
        row = translated[item["scene"]]
        field = f"{item['field']}_zh"
        if not isinstance(row.get(field), str) or not re.search(r"[\u3400-\u9fff]", row[field]):
            row[field] = f"未译（原文）：{item['english']}"
    return translated
