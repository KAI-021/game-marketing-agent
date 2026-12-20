"""Time the creator's existing shot plan without replacing its opening."""
from copy import deepcopy
import re

import video


def beats(seconds):
    return max(1, round(float(seconds) / 3))


def needs_timing(rows):
    return any(len(video.subtitle_sentences(row["narration"], row["seconds"])) != beats(row["seconds"])
               for row in rows)


def adapt(draft, event, rows):
    durations = [float(row["seconds"]) for row in rows]
    if any(not 3 <= n <= 25 for n in durations) or not 30 <= sum(durations) <= 60:
        raise ValueError("Each shot must be 3–25 seconds and the total must be 30–60 seconds.")
    plan = [dict(row, sentence_count=beats(row["seconds"])) for row in rows]
    feedback = ""
    for attempt in range(3):
        response = video.chat(
            "Time an existing English game promo. Return JSON {shots:[{beats:[{line,visual}],subtitle}]}. "
            "One shot per input in order. Each beats array must contain exactly sentence_count items. "
            "Each line is ONE natural English spoken sentence with terminal punctuation, 4-7 words for 3s, "
            "never more than 3 words per second. Each visual is a distinct concrete camera or edit cue "
            "for that line, no timestamps. Use only existing shots and permitted footage, no new facts, "
            "characters or effects. Vary framing and cuts rather than inventing actions. "
            "Remove any unsupported claims of power or combat strength. Close with an invitation "
            "grounded in the existing footage. Preserve the opening hook verbatim as the first line and retain the opening subtitle. "
            "Use a short English subtitle per shot, no more than 120 characters. Keep the closing intent. "
            "Do not repeat or pad lines. Respect the edited order and meaning.",
            {"plan": plan, "opening": draft.get("hook_preset"), "feedback": feedback})
        try:
            shots = response["shots"]
            if len(shots) != len(rows):
                raise ValueError("Return every shot in order.")
            updated = deepcopy(rows)
            for i, (row, shot, seconds) in enumerate(zip(updated, shots, durations), 1):
                count = beats(seconds)
                parts = shot["beats"]
                if len(parts) != count:
                    raise ValueError(f"Shot {i} needs exactly {count} beats.")
                lines, cues = [], []
                for j, part in enumerate(parts):
                    line, cue = part["line"].strip(), part["visual"].strip()
                    if i == 1 and j == 0:
                        line = video.subtitle_sentences(row["narration"], seconds)[0][2]
                    if (not re.search("[a-zA-Z]", line) or not cue or len(line.split()) > 3 * seconds / count
                            or len(video.subtitle_sentences(line, seconds)) != 1 or line in lines):
                        raise ValueError(f"Shot {i} needs one distinct short spoken line and visual per beat.")
                    if j < count - 1 and line[-1] not in ".!?":
                        line += "."
                    lines.append(line)
                    cues.append(f"{seconds*j/count:.2f}–{seconds*(j+1)/count:.2f}s {cue}")
                row["narration"] = " ".join(lines)
                if i != 1 or count > 1:
                    row["visual"] = " | ".join(cues)
                if i != 1:
                    row["subtitle"] = shot["subtitle"].strip()
            issues = video.check_script(updated) + video.narration_pacing_feedback(updated)
            if issues or needs_timing(updated):
                raise ValueError(" ".join(issues) or "Check sentence counts.")
            base = deepcopy(draft)
            first = updated[0]
            if (base.get("hook_preset") or {}).get("pattern_id") in ("creator-promo", "character-action-showcase"):
                base["hook_preset"].update(voiceover=first["narration"], on_screen_text=first["subtitle"],
                                           first_shot=first["visual"])
            return video.review_human_revision(base, event, updated)
        except (KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
            feedback = str(exc)
    raise ValueError("Timing review failed. " + feedback)
