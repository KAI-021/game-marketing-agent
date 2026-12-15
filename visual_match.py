import base64
from io import BytesIO
from pathlib import Path
import tempfile

from PIL import Image, ImageDraw

from asset_library import read_file, tokens
from pipeline import chat
from video import ffmpeg


MAX_WINDOWS = 8
FRAME_WIDTH = 252
FRAME_HEIGHT = 146


def spread_windows(rows):
    early = rows[::max(1, (len(rows) + 2) // 3)]
    return early + [name for name in rows if name not in early]


def candidate_names(scenes, clips):
    rankings = []
    for scene in scenes:
        terms = tokens(scene["visual"] + " " + scene["narration"])
        ranked = sorted(
            (name for name, clip in clips.items() if clip["length"] >= float(scene["seconds"])),
            key=lambda name: (-len(terms.intersection(clips[name]["tags"].split())), clips[name]["start"]),
        )
        grouped = {}
        for name in ranked:
            grouped.setdefault(clips[name]["digest"], []).append(name)
        # Sample separate parts of long sources before adjacent overlapping windows.
        spaced = [spread_windows(rows) for rows in grouped.values()]
        rankings.append([group[index] for index in range(max(map(len, spaced), default=0))
                         for group in spaced if index < len(group)])
    selected = {}
    for index in range(max(map(len, rankings), default=0)):
        for ranking in rankings:
            if index < len(ranking):
                selected[ranking[index]] = None
                if len(selected) == MAX_WINDOWS:
                    return list(selected)
    return list(selected)


def contact_sheet(path, clip, window_id):
    start, length = clip["start"], clip["length"]
    positions = [round(start + index * (length - 0.4) / 12, 2) for index in range(13)]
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
        result = chat(
            "Match requested shots to the actual visual evidence in the timestamped contact sheets. "
            "Keep each shot's requested duration. Return a match only if the sampled images visibly support "
            "the requested subject and action. Use at least two distinct frames for every match, in chronological "
            "order. Do not assume what happens between frames or rely on a filename. If the visual is a montage, "
            "needs multiple files, is unclear, or is absent, omit that shot. "
            "Return exactly one suggestion per supported shot as JSON "
            '{"matches":[{"shot":1,"window":"W1","frames":["W1F1","W1F2"],"observation":""}]}. '
            "Cite only frame IDs printed on that window. The observation should describe just what is visible.",
            {"shots": [{"shot": s["scene"], "visual": s["visual"], "seconds": s["seconds"]} for s in scenes],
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
        if (window and isinstance(observation, str) and observation.strip() and isinstance(citations, list)
                and len(citations) >= 2 and all(isinstance(key, str) and key in window["frames"] for key in citations)):
            times = [window["frames"][key] for key in citations]
            clip = clips[window["name"]]
            duration = float(scene["seconds"])
            earliest = max(clip["start"], times[-1] - duration + 0.02)
            latest = min(clip["start"] + clip["length"] - duration, times[0])
            if times == sorted(set(times)) and earliest <= latest:
                scene["asset"] = window["name"]
                scene["start"] = max(earliest, min(latest, times[0] - 0.3))
                timestamps = times
        row = {"Shot": scene["scene"], "Status": "Visual candidate" if timestamps else "Missing visual match",
               "Asset": scene["asset"], "Source start (s)": round(scene["start"], 2) if timestamps else None,
               "Evidence (s)": ", ".join(f"{time:.2f}" for time in timestamps),
               "Observation": observation.strip()[:500] if timestamps else "No valid visual evidence in the sampled windows."}
        audit.append(row)
    return scenes, audit
