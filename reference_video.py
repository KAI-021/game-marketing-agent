import base64
import os
import re
import subprocess
import tempfile
from pathlib import Path

from pipeline import chat, http
from video import ffmpeg, ffmpeg_binary

MAX_BYTES = 200 * 1024 * 1024
SCAN_SECONDS = 180


def measure(path):
    command = [ffmpeg_binary(), "-hide_banner", "-nostdin", "-i", path.name,
               "-t", str(SCAN_SECONDS), "-an", "-vf",
               r"scale=320:-2,select=gt(scene\,0.28),showinfo",
               "-f", "null", "-"]
    result = subprocess.run(command, cwd=path.parent, capture_output=True, timeout=90)
    log = result.stderr.decode("utf-8", "replace")
    duration = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", log)
    if result.returncode or not duration:
        raise ValueError("Cannot read the reference clip's video stream or duration")
    hours, minutes, seconds = map(float, duration.groups())
    length = hours * 3600 + minutes * 60 + seconds
    if length < 3:
        raise ValueError("A reference clip needs at least three seconds")
    limit = min(length, SCAN_SECONDS)
    cuts = [round(float(t), 2) for t in re.findall(r"\bpts_time:([0-9.]+)", log) if float(t) <= limit]
    has_audio = re.search(r"Stream #\d+:\d+.*Audio:", log) is not None
    return length, limit, cuts, has_audio


def asr_opening(path, has_audio):
    if not has_audio:
        return {"status": "No audio track", "text": ""}
    key = os.getenv("DEEPSEEK_API_KEY")
    if not key:
        return {"status": "Transcription is not configured", "text": ""}
    try:
        ffmpeg(["-i", path.name, "-t", "6", "-vn", "-ac", "1", "-ar", "16000",
                "-c:a", "pcm_s16le", "opening.wav"], path.parent)
        wav = (path.parent / "opening.wav").read_bytes()
        result = http("https://api.deepseek.com/v1/tools/asr", key=key,
                      files={"file": ("opening.wav", wav, "audio/wav")}, timeout=35)
        text = result["text"].strip()
    except (ValueError, KeyError, AttributeError, OSError, subprocess.TimeoutExpired):
        return {"status": "Transcription failed; audio content is unverified", "text": ""}
    return {"status": "Automatic transcript" if text else "No speech detected", "text": text}


def sample_frames(path, length):
    positions = [round(i / 4, 2) for i in range(12)]
    positions.extend(
        sorted({round((length - .3) * fraction, 2) for fraction in (.22, .4, .58, .76, .95)} - set(positions))
    )
    frames, images = [], []
    for position in sorted(positions):
        frame = path.parent / "sample.jpg"
        frame.unlink(missing_ok=True)
        ffmpeg(["-ss", str(position), "-i", path.name, "-frames:v", "1",
                "-vf", "scale=640:960:force_original_aspect_ratio=decrease",
                "-q:v", "3", frame.name], path.parent)
        if not frame.is_file():
            continue
        ident = f"F{len(frames) + 1}"
        frames.append({"id": ident, "seconds": position})
        images.extend([
            {"type": "text", "text": f"{ident} · {position:.2f}s"},
            {"type": "image_url", "image_url": {
                "url": "data:image/jpeg;base64," + base64.b64encode(frame.read_bytes()).decode("ascii")}},
        ])
    if sum(frame["seconds"] < 3 for frame in frames) < 5:
        raise ValueError("Too few sampled frames in the first three seconds")
    return frames, images


def inspect_reference(content, label, url="", views=None, account_average=None):
    if not content or len(content) > MAX_BYTES:
        raise ValueError("Reference media must be between one byte and 200 MB")
    with tempfile.TemporaryDirectory(prefix="capstone-ref-") as folder:
        path = Path(folder) / "reference.mp4"
        path.write_bytes(content)
        length, limit, cuts, has_audio = measure(path)
        frames, images = sample_frames(path, limit)
        audio = asr_opening(path, has_audio)
    facts = {"duration": round(length, 2), "observed_seconds": round(limit, 2),
             "possible_cuts": cuts, "opening_audio": audio, "frames": frames}
    result = chat(
        'Analyze a short reference video using timestamped sampled frames, approximate visual cuts, and the opening transcript. '
        'Describe the hook within three seconds, pacing, caption style, and a technique to reuse. '
        'Do not invent missing captions, action, audio, views, or audience responses. '
        'When transcription fails, discuss visuals only. Frame samples do not show what happens between frames. '
        'Quote short readable screen text and distinguish title graphics from dialogue captions. '
        'Cite frame IDs for each observation. Cut estimates are approximate. '
        'Return JSON {"hook":{"observation":"","frames":["F1"],"why":""},'
        '"pace":{"observation":"","frames":["F3"]},"captions":{"observation":"","frames":["F1"]},'
        '"transfer":"","limitations":""}. Cite only known frame IDs. Hook frames must be before three seconds.',
        facts, image_blocks=images)
    timestamps = {frame["id"]: frame["seconds"] for frame in frames}
    for key in ("hook", "pace", "captions"):
        item = result[key]
        if (not isinstance(item.get("observation"), str) or not item["observation"].strip()
                or not isinstance(item.get("frames"), list) or not item["frames"]
                or any(frame not in timestamps for frame in item["frames"])):
            raise ValueError(f"Reference breakdown has invalid citations: {key}")
        if key == "hook" and any(timestamps[frame] >= 3 for frame in item["frames"]):
            raise ValueError("Hook references a frame outside the first three seconds")
        item["seconds"] = [timestamps[frame] for frame in item["frames"]]
    return {"reference": label, "url": url, "views": views,
            "account_average": account_average,
            "performance_verified": bool(views and account_average), **facts,
            **{key: result[key] for key in ("hook", "pace", "captions", "transfer", "limitations")}}
