from time import perf_counter

from pipeline import now


def step(state, name, execute):
    started = perf_counter()
    status = "Failed"
    try:
        result = execute()
        status = "Completed"
        return result
    finally:
        history = state.setdefault("workflow_log", [])
        history.append({"Stage": name, "Status": status,
                        "Seconds": round(perf_counter() - started, 2), "Time (UTC)": now().isoformat()})
        del history[:-50]


def shot_brief(draft, topic):
    references = {row["structure_id"]: row for row in draft.get("breakdown", [])
                  if row.get("structure_id")}
    evidence = {row["id"]: row for row in topic.get("evidence", [])}
    lines = [f"# {draft['title']}", "", "## Opening hook",
             draft["scenes"][0]["visual"], draft["scenes"][0].get("purpose", "")]
    if preset := draft.get("hook_preset"):
        lines += ["", f"Default opening template — {preset['title']}. This is an editorial template."]
    elif not references:
        lines += ["", "This is an original hook proposal. No benchmark footage was analyzed for this draft."]
    lines += ["", "## Shot list"]
    elapsed = 0.0
    for scene in draft["scenes"]:
        end = elapsed + scene["seconds"]
        lines += ["", f"### Shot {scene['scene']} ({elapsed:g}–{end:g} seconds)", "",
                  f"- Film or find {scene['visual']}",
                  f"- Intended effect — {scene.get('purpose', '')}",
                  f"- Narration — {scene['narration']}",
                  f"- On-screen text — {scene['subtitle']}"]
        for ident in scene["evidence_ids"]:
            if ident in evidence:
                lines.append(f"- [Evidence {ident}]({evidence[ident]['url']})")
        for ident in scene.get("structure_ids", []):
            if ident in references:
                reference = references[ident]
                label = f"Reference technique {ident} — {reference.get('transfer', reference.get('reference', ''))}"
                if reference.get("url"):
                    label += f" ([source video]({reference['url']}))"
                lines.append("- " + label)
        elapsed = end
    if draft.get("review_notes"):
        lines += ["", "## Review notes", "", *[f"- {note}" for note in draft["review_notes"]]]
    return "\n".join(lines) + "\n"
