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
    if not isinstance(rows, list) or len(rows) != len(source):
        raise ValueError("Storyboard translation did not cover every shot")
    translated = {}
    for original, row in zip(source, rows):
        if not isinstance(row, dict) or row.get("scene") != original["scene"]:
            raise ValueError("Storyboard translation changed the shot order")
        for field in ("narration_zh", "subtitle_zh", "visual_zh"):
            value = row.get(field)
            if not isinstance(value, str) or not re.search(r"[\u3400-\u9fff]", value):
                raise ValueError("Storyboard translation is missing Chinese text")
        translated[original["scene"]] = row
    return translated
