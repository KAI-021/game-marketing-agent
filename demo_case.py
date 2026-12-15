import argparse
import hashlib
import io
import json
import math
import os
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from briefing import make_cards
from pipeline import DATA, ROOT, analyze, evidence, month_start, now
from reference_video import inspect_reference
from video import check_script, draft, ffmpeg, render, speech

OFFICIAL_URL = "https://www.identityvgame.com/en/news/announcement/20261209/35288_1322574.html"
DISCUSSION_URL = "https://www.reddit.com/r/IdentityV/comments/1ye35f0/point_of_divergence_aboutwhat_to_expect_arriving/"
TRAILER_URL = "https://www.youtube.com/watch?v=WwFhi1V7sqk"

TOPIC = {
    "game": "Identity V",
    "title": "Point of Divergence: Five days for one manuscript",
    "kind": "topic",
    "angle": "Introduce the five-day manor bargain as a spoiler-free mystery; avoid inventing plot details.",
    "demand": "A December community thread explains what to expect from the expansion. Demand is unverified.",
    "sentiment": "Unverified",
    "lifecycle": "Insufficient evidence",
    "evidence": [
        {"id": 901, "source": "Official announcement", "url": OFFICIAL_URL,
         "quote": 'The host promised to return it after five days, provided that "I" followed the rules and remained in the manor.',
         "note": "The December 10 update lists the first part of the story as available."},
        {"id": 902, "source": "Reddit (manual reference)", "url": DISCUSSION_URL,
         "quote": "After maintenance on Dec 10th, we’ll get the new side-story expansion: Point of Divergence.",
         "note": "Published in December; this is a community discussion, not a trend estimate."},
        {"id": 903, "source": "Official trailer page", "url": TRAILER_URL,
         "quote": 'The new side story, "Point of Divergence," begins on December 10!',
         "note": "Official preview; its imagery is not used in this export."},
        {"id": 904, "source": "Reddit (manual reference)",
         "url": "https://www.reddit.com/r/IdentityV/comments/1ye1lrg/point_of_divergence_game_0_live_action/",
         "quote": "Also his lore seems very interesting torn between becoming another person vs being his own identity",
         "note": "Individual reaction to the official trailer."},
    ],
}


def srt_time(seconds):
    millis = round(seconds * 1000)
    whole, remainder = divmod(millis, 1000)
    minutes, second = divmod(whole, 60)
    hour, minute = divmod(minutes, 60)
    return f"{hour:02d}:{minute:02d}:{second:02d},{remainder:03d}"


def write_subtitles(scenes, measured, output):
    position = 0
    sections = []
    for scene in sorted(scenes, key=lambda shot: shot["order"]):
        end = position + measured[scene["scene"]]
        sections.append(f"{len(sections) + 1}\n{srt_time(position)} --> {srt_time(end)}\n{scene['narration']}")
        position += scene["seconds"]
    output.write_text("\n\n".join(sections) + "\n", encoding="utf-8")


def find_story(candidates):
    for row in candidates:
        ids = {source["id"] for source in row["evidence"]}
        if ids.intersection({901, 903}) and ids.intersection({902, 904}):
            return row
    return None


def discover(case_evidence):
    cutoff = month_start()
    snapshot = {}
    for game in ("genshin", "identityv"):
        posts = evidence(game, since=cutoff)
        if game == "identityv":
            posts = [{**row, "lang": "en", "text": row["quote"], "published": "December 2026",
                      "origin": "manual"} for row in case_evidence] + posts
        result = analyze(posts)
        snapshot[game] = {"input_posts": len(posts), "candidates": result}
    selected = find_story(snapshot["identityv"]["candidates"])
    if selected:
        selected = {**selected, "game": "Identity V", "lifecycle": "Insufficient evidence",
                    "approval": "Proposed by the agent; awaiting operator approval"}
    return selected, snapshot


def calibration_reference():
    labels = [("ONE LOCKED ROOM", "OPENING QUESTION"),
              ("ONE CLUE", "THE SETUP"),
              ("WHAT WOULD YOU DO?", "CLOSING QUESTION")]
    with tempfile.TemporaryDirectory(prefix="capstone-calibration-") as directory:
        root = Path(directory)
        font = ImageFont.load_default(size=36)
        sub = ImageFont.load_default(size=19)
        for index, ((headline, lower), color) in enumerate(zip(labels, ["#191723", "#314c50", "#602f3b"])):
            frame = Image.new("RGB", (360, 640), color)
            draw = ImageDraw.Draw(frame)
            draw.text((180, 300), headline, font=font, fill="white", anchor="mm")
            draw.text((180, 490), lower, font=sub, fill="#ffdeb1", anchor="mm")
            frame.save(root / f"card{index}.png")
        opening = speech("One locked room. Would you go inside?")
        (root / "voice.wav").write_bytes(opening)
        ffmpeg(["-loop", "1", "-t", "1.5", "-i", "card0.png",
                "-loop", "1", "-t", "3.5", "-i", "card1.png",
                "-loop", "1", "-t", "3", "-i", "card2.png", "-i", "voice.wav",
                "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]",
                "-map", "[v]", "-map", "3:a:0", "-af", "apad", "-t", "8",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "reference.mp4"], root)
        return inspect_reference((root / "reference.mp4").read_bytes(), "Original calibration video")


def generate(confirmed=False):
    DATA.mkdir(exist_ok=True)
    snapshot_path = DATA / "release-analysis.json"
    if snapshot_path.is_file():
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
        selected = find_story(snapshot["identityv"]["candidates"])
    else:
        selected, snapshot = discover(TOPIC["evidence"])
        snapshot_path.write_text(json.dumps(snapshot, ensure_ascii=True, indent=2), encoding="utf-8")
    topic = ({**selected, "game": "Identity V", "lifecycle": "Insufficient evidence"}
             if selected else dict(TOPIC))
    topic["approval"] = "Operator approved Point of Divergence" if confirmed else "Awaiting operator approval"
    additional = [source for source in TOPIC["evidence"] if source["id"] not in
                  {row["id"] for row in topic["evidence"]}]
    topic["evidence"] = [*topic["evidence"], *additional]
    benchmark_data = DATA / "reference-anarch.json"
    calibration_data = DATA / "reference-calibration.json"
    if benchmark_data.is_file():
        reference = json.loads(benchmark_data.read_text(encoding="utf-8"))
    elif calibration_data.is_file():
        reference = json.loads(calibration_data.read_text(encoding="utf-8"))
    else:
        reference = calibration_reference()
        reference["reference_scope"] = "Original controlled calibration clip. Not a verified viral comparator."
        calibration_data.write_text(json.dumps(reference, ensure_ascii=True, indent=2), encoding="utf-8")
    result = draft(topic, [reference], ["editorial graphics", "source-based English text"])
    candidate = {"topic": topic, "references": [reference], "draft": result, "generated_at": now().isoformat()}
    (DATA / "candidate-draft.json").write_text(json.dumps(candidate, ensure_ascii=True, indent=2), encoding="utf-8")
    print(json.dumps({"reference": reference["reference"], "hook": reference["hook"],
                      "cuts": reference["possible_cuts"], "audio": reference["opening_audio"],
                      "draft": result["scenes"], "warnings": result["warnings"]}, ensure_ascii=True))


def review_and_render(reviewed_path):
    case = json.loads((DATA / "candidate-draft.json").read_text(encoding="utf-8"))
    scenes = json.loads(reviewed_path.read_text(encoding="utf-8"))
    errors = check_script(scenes)
    if errors:
        raise ValueError(" / ".join(errors))
    ids = {source["id"] for source in case["topic"]["evidence"]}
    for scene in scenes:
        if not scene.get("evidence_ids") or not set(scene["evidence_ids"]) <= ids:
            raise ValueError("The reviewed scene cites unknown evidence")
        scene["asset"] = f"Editorial card {scene['scene']}"
    audio_cache = DATA / "reviewed-voice"
    audio_cache.mkdir(exist_ok=True)

    def recorded_line(line):
        settings = [os.getenv("CAPSTONE_TEXT_PROVIDER", "openai"), os.getenv("CAPSTONE_VOICE_PROVIDER", ""),
                    os.getenv("DEEPSEEK_VOICE", "stella"), os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts"), line]
        ident = hashlib.sha256(json.dumps(settings).encode()).hexdigest()
        path = audio_cache / f"{ident}.wav"
        if not path.is_file():
            path.write_bytes(speech(line))
        return path.read_bytes()

    with ThreadPoolExecutor(max_workers=2) as pool:
        lines = list(dict.fromkeys(scene["narration"] for scene in scenes))
        voices = dict(zip(lines, pool.map(recorded_line, lines)))
    audio_lengths = {}
    for scene in scenes:
        with wave.open(io.BytesIO(voices[scene["narration"]]), "rb") as stream:
            length = stream.getnframes() / stream.getframerate()
        audio_lengths[scene["scene"]] = round(length, 2)
        scene["seconds"] = max(scene["seconds"], math.ceil(length + 0.2))
    errors = check_script(scenes)
    if errors:
        raise ValueError(" / ".join(errors))
    movie = render(scenes, make_cards(scenes, "Identity V / Point of Divergence"), voices)
    destination = ROOT / "demo"
    destination.mkdir(exist_ok=True)
    (destination / "preview.mp4").write_bytes(movie)
    write_subtitles(scenes, audio_lengths, destination / "subtitles.en.srt")
    record = {
        "notice": "Dated case walkthrough. The preview uses original editorial graphics and AI narration. "
                  "The operator approves the final preview.",
        "topic": case["topic"],
        "trend_audit": case.get("trend_audit", {}),
        "references": case["references"],
        "production": {"scenes": scenes, "narration_seconds": audio_lengths,
                       "duration_target_seconds": sum(s["seconds"] for s in scenes),
                       "checks": "Reviewed evidence, matching, timing, and AI disclosure",
                       "draft_created_at": case["generated_at"]},
    }
    (destination / "case.json").write_text(json.dumps(record, ensure_ascii=True, indent=2), encoding="utf-8")
    print(json.dumps(record["production"], ensure_ascii=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reviewed-scenes", type=Path)
    parser.add_argument("--confirm-topic", action="store_true")
    args = parser.parse_args()
    if args.reviewed_scenes:
        review_and_render(args.reviewed_scenes)
    else:
        generate(confirmed=args.confirm_topic)
