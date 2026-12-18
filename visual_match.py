import base64
from io import BytesIO
from pathlib import Path
import tempfile

from PIL import Image, ImageDraw

from asset_library import read_file, tokens
from pipeline import chat
from video import ffmpeg


MAX_WINDOWS = 8
FRAMES_PER_WINDOW = 13
FRAME_WIDTH = 252
FRAME_HEIGHT = 146


def match_terms(text):
    aliases = {"words": "write", "writing": "write", "written": "write",
               "costumes": "costume", "outfits": "costume", "outfit": "costume",
               "fashion": "costume", "skins": "costume", "skin": "costume",
               "skating": "skate", "skates": "skate", "gifts": "gift",
               "wrapping": "wrap", "wrapped": "wrap"}
    filler = {"and", "are", "for", "the", "you", "your", "record", "capture", "open", "look"}
    return {aliases.get(term, term) for term in tokens(text) - filler}


def title_candidates(scene, clips):
    desired = match_terms(scene["visual"] + " " + scene["narration"])
    generic = {"christmas", "event", "map", "snow", "winter", "new", "player"}
    ranked = []
    seen = set()
    for name, clip in clips.items():
        if clip["digest"] in seen or clip["duration"] < float(scene["seconds"]):
            continue
        seen.add(clip["digest"])
        overlap = desired & match_terms(clip["title"] + " " + clip["tags"])
        distinctive = overlap - generic
        if distinctive:
            ranked.append((len(distinctive), len(overlap), clip["title"], name))
    ranked.sort(key=lambda row: (-row[0], -row[1], row[2]))
    return [row[3] for row in ranked]


def candidate_names(scenes, clips):
    by_source = {}
    for name, clip in clips.items():
        by_source.setdefault(clip["digest"], []).append(name)
    selected = {}
    for scene in scenes:
        ranked_sources = title_candidates(scene, clips)
        if not ranked_sources:
            ranked_sources = list(next(iter(rows)) for rows in by_source.values())
        for source_name in ranked_sources:
            rows = [name for name in by_source[clips[source_name]["digest"]]
                    if clips[name]["length"] >= float(scene["seconds"])]
            # Titles choose the file. Then scan successive 30-second regions
            # of that file before spending the frame budget on other files.
            regions = {}
            for name in rows:
                regions.setdefault(int(clips[name]["start"] // 30), name)
            for name in regions.values():
                selected[name] = None
                if len(selected) == MAX_WINDOWS:
                    return list(selected)
    return list(selected)


def contact_sheet(path, clip, window_id):
    start, length = clip["start"], clip["length"]
    # Cover the whole candidate window without multiplying frame extraction cost.
    sampled = max(0.4, length - 0.1)
    positions = [round(start + index * sampled / (FRAMES_PER_WINDOW - 1), 2)
                 for index in range(FRAMES_PER_WINDOW)]
    frames = {}
    sheet = Image.new("RGB", (FRAME_WIDTH * 4, (FRAME_HEIGHT + 22) * 4), "#101114")
    draw = ImageDraw.Draw(sheet)
    for position in positions:
        frame = path.parent / "frame.jpg"
        frame.unlink(missing_ok=True)
        try:
            ffmpeg(["-ss", str(position), "-i", path.name, "-frames:v", "1", "-an",
                    "-vf", f"scale={FRAME_WIDTH}:{FRAME_HEIGHT}:force_original_aspect_ratio=decrease",
                    frame.name], path.parent)
        except ValueError as exc:
            if "received no packets" not in str(exc):
                raise
        if not frame.is_file():
            continue
        index = len(frames)
        ident = f"{window_id}F{index + 1}"
        x, y = index % 4 * FRAME_WIDTH, index // 4 * (FRAME_HEIGHT + 22)
        with Image.open(frame) as still:
            sheet.paste(still, (x + (FRAME_WIDTH - still.width) // 2, y + (FRAME_HEIGHT - still.height) // 2))
        draw.text((x + 7, y + FRAME_HEIGHT + 3), f"{ident} / {position:.2f}s", fill="white")
        frames[ident] = position
    buffer = BytesIO()
    sheet.save(buffer, "JPEG", quality=82)
    return frames, {
        "type": "image_url",
        "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")},
    }


def match_visual(game, scenes, clips):
    scenes = [{**scene, "asset": "", "start": 0.0} for scene in scenes]
    names = candidate_names(scenes, clips)
    windows, images = {}, []
    if names:
        with tempfile.TemporaryDirectory(prefix="capstone-visual-") as directory:
            root = Path(directory)
            paths = {}
            for index, name in enumerate(names, 1):
                clip = clips[name]
                digest = clip["digest"]
                if digest not in paths:
                    path = root / f"source-{index}.video"
                    path.write_bytes(read_file(game, digest))
                    paths[digest] = path
                ident = f"W{index}"
                frames, image = contact_sheet(paths[digest], clip, ident)
                if len(frames) < 2:
                    continue
                windows[ident] = {"name": name, "frames": frames}
                images.extend([{"type": "text", "text": f"Timestamped contact sheet {ident}"}, image])

    proposals = {}
    if windows:
        preferred = {}
        for scene in scenes:
            titled = title_candidates(scene, clips)
            digests = {clips[name]["digest"] for name in titled}
            preferred[scene["scene"]] = [ident for ident, window in windows.items()
                                          if not digests or clips[window["name"]]["digest"] in digests]
        result = chat(
            "Match requested shots to the actual visual evidence in the timestamped contact sheets. "
            "First use the file title to choose the likely video, then locate the action inside that video. "
            "The preferred windows below identify likely files, not verified timestamps. "
            "Keep each shot's requested duration. Return a match only if sampled images visibly support "
            "the requested subject and action. Cite two distinct frames for moving actions; one clear frame "
            "is enough for a static screen or text. Cite frames in chronological order. "
            "The uploaded source may itself be an edited montage: find a continuous matching segment "
            "inside it, and ignore cuts elsewhere in the file. Do not assume what happens between frames or "
            "rely on a filename. If no continuous segment visibly supports the action, omit that shot. "
            "Return exactly one suggestion per supported shot as JSON "
            '{"matches":[{"shot":1,"window":"W1","frames":["W1F1","W1F2"],"observation":""}]}. '
            "Cite only frame IDs printed on that window. The observation should describe just what is visible.",
            {"shots": [{"shot": s["scene"], "visual": s["visual"], "seconds": s["seconds"]} for s in scenes],
             "preferred_windows": preferred,
             "windows": {key: val["frames"] for key, val in windows.items()}},
            image_blocks=images,
        )
        matches = result.get("matches")
        if not isinstance(matches, list):
            raise ValueError("The visual matcher did not return a list of shot proposals.")
        allowed_shots = {scene["scene"] for scene in scenes}
        for item in matches:
            if isinstance(item, dict) and type(item.get("shot")) is int and item["shot"] in allowed_shots:
                proposals.setdefault(item["shot"], item)

    audit = []
    for scene in scenes:
        proposed = proposals.get(scene["scene"], {})
        window_id = proposed.get("window")
        window = windows.get(window_id) if isinstance(window_id, str) else None
        observation = proposed.get("observation")
        citations = proposed.get("frames")
        timestamps = []
        static = bool(match_terms(scene["visual"] + " " + scene["narration"]) &
                      {"write", "costume", "screen", "text", "reward"})
        if (window and isinstance(observation, str) and observation.strip() and isinstance(citations, list)
                and len(citations) >= (1 if static else 2)
                and all(isinstance(key, str) and key in window["frames"] for key in citations)):
            times = [window["frames"][key] for key in citations]
            clip = clips[window["name"]]
            duration = float(scene["seconds"])
            earliest = max(clip["start"], times[-1] - duration + 0.02)
            latest = min(clip["start"] + clip["length"] - duration, times[0])
            if times == sorted(set(times)) and earliest <= latest:
                scene["asset"] = window["name"]
                scene["start"] = max(earliest, min(latest, times[0] - 0.3))
                timestamps = times
        titled = title_candidates(scene, clips) if not timestamps else []
        row = {"Shot": scene["scene"], "Status": ("Visual candidate" if timestamps else
               "Title suggestion" if titled else "Missing visual match"),
               "Asset": scene["asset"] or (titled[0] if titled else ""),
               "Source start (s)": round(scene["start"], 2) if timestamps else None,
               "Evidence (s)": ", ".join(f"{time:.2f}" for time in timestamps),
               "Observation": observation.strip()[:500] if timestamps else (
                   "No decodable frames were sampled from this upload." if not windows else
                   "The title suggests this source, but no matching timestamp was verified. Choose an in-point manually below."
                   if titled else "The sampled frames did not verify this exact shot; choose its clip and in-point manually below."
               )}
        audit.append(row)
    return scenes, audit
