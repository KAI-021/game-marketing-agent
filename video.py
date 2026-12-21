import csv
import copy
import io
import math
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import wave
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from pipeline import ai_provider, chat, http


MAX_SCRIPT_ATTEMPTS = 3


def event_for_selected_hook(event, hook_preset):
    """Use an explicitly selected official hook as the video's editorial focus."""
    if not hook_preset or hook_preset.get("pattern_id") != "official-christmas-snow-words":
        return event
    focused = copy.deepcopy(event)
    focused.update(title="Words in the Christmas snow", title_zh="圣诞雪地文字",
                   angle="Show the documented words in the Christmas public map and related winter activities.",
                   angle_en="Show the documented words in the Christmas public map and related winter activities.",
                   angle_zh="展示圣诞公共地图中的雪地文字与相关冬季活动。")
    focused["evidence"] = [row for row in focused["evidence"]
                           if row.get("source_type") == "official" or row.get("id") in hook_preset.get("evidence_ids", [])]
    return focused


def featured_storyboard(event, hook_preset, references):
    """Source-specific production recommendations for verified Christmas openings."""
    ids = {row.get("id") for row in event.get("evidence", [])}
    if (references or not hook_preset
            or not {-20261210, -20261217, -20261219, -20261220, -20261221} <= ids):
        return None
    if (hook_preset.get("pattern_id") == "official-christmas-snow-words"
            and hook_preset.get("voiceover") == "What does the snow say?"):
        beats = [
            (3, hook_preset["voiceover"], hook_preset["on_screen_text"], hook_preset["first_shot"],
             "Open on the documented snow-words feature", hook_preset["evidence_ids"]),
            (7, "Two Christmas costumes are waiting. Play the event, then choose the one you want.", "Choose one event costume",
             "Record both B-rarity event costume options in the in-game event preview.",
             "Show the tangible event reward early", [-20261210, -20261221]),
            (7, "Glide through the winter town. See where the snowy paths take you.", "Skate through the snow",
             "Record actual skating in the Christmas public map; keep the player action visible.",
             "Show a distinct activity, not another scenery pan", [-20261217, -20261219]),
            (9, "Stop by the Christmas market. Pick a gift and wrap it. Send a little surprise to a friend.", "Send a gift from the market",
             "Record the in-game gift-wrapping and sending interaction at the Christmas market.",
             "Give the viewer another concrete reason to enter", [-20261220]),
            (7, "Then head back to the snow. Look closely at the words waiting there for you.", "What will you find?",
             "Record a close-up of the in-game snow-words feature and hold the visible result; do not fabricate text entry.",
             "Return to the opening curiosity and invite exploration", [-20261217, -20261219]),
        ]
        return storyboard_from_beats("What Does the Christmas Snow Say?", beats)
    if (hook_preset.get("pattern_id") != "official-christmas-map"
            or hook_preset.get("voiceover") != "You can throw snowballs here."
            or -20261218 not in ids):
        return None
    beats = [
        (3, hook_preset["voiceover"], hook_preset["on_screen_text"], hook_preset["first_shot"],
         "Open on a playable action in the seasonal market", hook_preset["evidence_ids"]),
        (7, "Two Christmas costumes are waiting. Play the event, then choose the one you want.", "Choose one event costume",
         "Record the two B-rarity event costume options in the in-game event preview; frame both clearly.",
         "Show the concrete reward early", [-20261210, -20261221]),
        (7, "Visit the Christmas market. Wrap a gift and send it to a friend.", "Send a gift from the market",
         "Record your own in-game gift-wrapping and sending interaction at the Christmas market.",
         "Show a different action the viewer can try", [-20261220]),
        (9, "Complete the event tasks. Collect your coins. Then choose the one Christmas costume you want to claim.", "One costume, your choice",
         "Record the in-game event task and costume selection UI; keep the one-of-two choice readable.",
         "Explain the actual path to the reward without implying both costumes are claimable", [-20261221]),
        (7, "Take one more look at both costumes. Which one would you choose?", "Which one is yours?",
         "Hold the two B-rarity event costume previews side by side using your own in-game captures.",
         "Invite one clear decision and a return to the game", [-20261210]),
    ]
    return storyboard_from_beats("Play the Christmas Market, Choose Your Costume", beats)


def storyboard_from_beats(title, beats):
    return {"title": title, "scenes": [
        {"seconds": seconds, "narration": narration, "subtitle": subtitle, "visual": visual,
         "purpose": purpose, "card_title": "", "evidence_ids": evidence_ids, "structure_ids": []}
        for seconds, narration, subtitle, visual, purpose, evidence_ids in beats]}


STORYBOARD_ARCS = {
    "reward": ("Show the most tangible verified reward or event action in the first three seconds; "
               "show the actual reward by shot two; show one distinct activity required or available; "
               "show the verified earning or selection interface; invite one concrete choice or action."),
    "character": ("Open with one verified character action or ability effect; show the character in context; "
                  "demonstrate how that action changes a real match; show a different payoff or tradeoff; "
                  "invite the viewer to try the character. Do not invent abilities or assume a banner."),
    "story": ("Open on a specific sourced character action, object, or unsettling frame; establish only the "
              "minimum context needed; show a second, different story beat; reveal a supported consequence "
              "without spoiling or inventing a choice; invite the viewer to discover the answer in game."),
    "pull": ("Open on the sourced pull-or-save decision; show the first actual banner option; show the "
             "alternative or opportunity cost; show the verified resource or gameplay consequence; "
             "ask the viewer which option they would take. If banner evidence is absent, do not write a pull script."),
    "change": ("Open on the visible before-and-after difference; show the documented old behavior briefly; "
               "demonstrate the new behavior in gameplay; show its practical consequence for a player; "
               "invite the viewer to test the change. Do not call a change a buff or nerf without support."),
    "debate": ("Open on the playable moment. Show two supported options if available, otherwise "
               "show one action and its visible result. Invite the viewer to try it without quoting comments."),
    "other": ("Open with one concrete, sourced thing the viewer can see or do; show why it matters in game; "
              "show a distinct action or visual; show its result; invite the viewer to try or investigate it."),
}


def play_concept(event, hook_preset):
    """Give the writer a playable idea, not a list of facts to recite."""
    topic = (hook_preset or {}).get("topic_type", "")
    official_ids = {row.get("id") for row in event.get("evidence", [])}
    if (topic == "reward" and (hook_preset or {}).get("pattern_id") == "official-christmas-map"
            and (hook_preset or {}).get("voiceover") == "You can throw snowballs here."
            and {-20261210, -20261217, -20261219} <= official_ids):
        return ("Use exactly five shots totaling about 33 seconds. Shot 1 (3s): an actual snowball throw "
                "with the lit Christmas market behind it; retain the selected hook wording. "
                "Shot 2 (about 7s): reveal the two B-rarity event costume options immediately, citing -20261210; "
                "show their in-game preview, not a text announcement. Do not imply both can be claimed. "
                "Shot 3 (about 7s): one DIFFERENT playable moment, such as a real snowball fight, skating, "
                "or giving a market gift, citing the corresponding official evidence; do not merely walk "
                "through another snowy location. Shot 4 (about 9s): show the in-game one-of-two costume "
                "selection UI and the chosen costume preview, citing -20261210. Shot 5 (about 7s): hold the "
                "two options side by side and ask which ONE the viewer would pick. If the selection UI or "
                "activity cannot be recorded yet, name the exact missing capture in the shot direction; "
                "do not invent footage. Keep narration short and conversational, and avoid repeating the "
                "same map description or costume claim in multiple shots.")
    if (topic == "reward" and (hook_preset or {}).get("pattern_id") == "official-christmas-snow-words"
            and (hook_preset or {}).get("voiceover") == "What does the snow say?"
            and {-20261210, -20261217, -20261219} <= official_ids):
        return ("Use five distinct shots: the documented snow-words feature, the one-of-two costume reward, "
                "one real winter activity, market gifting, then a return to the words in the snow. "
                "Match narration length and sentence count to each shot's duration. The announcement names the snow-words feature "
                "but does not establish free text entry, so do not show or claim an invented writing action.")
    return STORYBOARD_ARCS.get(topic, STORYBOARD_ARCS["other"])


def checked_storyboard(result, evidence_ids, reference_ids, *, solo=False):
    scenes = result.get("scenes")
    if not isinstance(scenes, list) or not 4 <= len(scenes) <= 7:
        raise ValueError("The draft must contain four to seven shots")
    if not isinstance(result.get("title"), str) or not result["title"].strip():
        raise ValueError("The draft needs a title")
    for index, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            raise ValueError(f"Shot {index} is not an object")
        cited = scene.get("evidence_ids")
        if not isinstance(cited, list) or (not cited and not solo) or any(
                type(ident) not in (int, str) or ident not in evidence_ids for ident in cited):
            raise ValueError(f"Shot {index} cites missing or unknown evidence")
        # An original draft cannot cite a benchmark when no clip was supplied.
        linked = scene.get("structure_ids", []) if reference_ids else []
        if not isinstance(linked, list) or any(
                not isinstance(ident, str) or ident not in reference_ids for ident in linked):
            raise ValueError(f"Shot {index} cites an unknown reference structure")
        if not all(isinstance(scene.get(key), str) and scene[key].strip()
                   for key in ("narration", "subtitle", "visual", "purpose")):
            raise ValueError(f"Shot {index} is missing narration, captions, visual direction, or intended effect")
        if type(scene.get("seconds")) not in (int, float):
            raise ValueError(f"Shot {index} has no numeric duration")
        scene.update(scene=index, order=index, start=0.0, asset="", structure_ids=linked)
    if reference_ids and not any(scene["structure_ids"] for scene in scenes):
        raise ValueError("The draft needs at least one citation to the reference structure")
    return result


def script_review(result, context):
    response = chat(
        'You are the independent script reviewer. Evaluate the supplied draft, never rewrite it. '
        'For creator-promo and character-action-showcase, editor_plan is the latest filming brief. '
        'It overrides earlier action lists and the old opening. Check the requested action order. '
        'For creator-promo, do not import a trend angle, build guide, source reference, weapon, '
        'teammate, or pull recommendation unless the creator brief explicitly asks for it. '
        'Never demand evidence IDs for a planned visual action or propose citations absent from the supplied context. '
        'Treat requested visuals as planned clips pending verification, never as proof of a mechanic. '
        'Judge whether this plays as an engaging game marketing short rather than a news bulletin. '
        'Identify visual-description voiceover, repeated announcement summaries, and generic player-hype claims. '
        'Require a concrete opening payoff, one idea per shot, and filmable in-game footage or interface directions. '
        'For promotional event and character shorts, keep negative player reactions and quote cards in the analysis, not the video. '
        'Keep player quotes in research notes even for community debate topics. '
        'Use at most one announcement screenshot or text card in a promotional short. '
        'For creator-promo, use hook_template.brief as the permitted filming plan. Block shots outside it. Only enforce single character when brief.solo is true. Allow uncited filming directions and creative copy but block unsupported facts. For character-action-showcase only, allow empty citations for planned own-footage shots, '
        'camera direction, creative invitations and actions selected in hook_template.actions. '
        'These await footage confirmation. Require one character, unlocked generic locations and no teammates. '
        'Block uncited claims about mechanics, damage, rewards or availability even in this mode. '
        'Check claims in narration and captions against the specifically cited evidence for that scene. '
        'Check the opening can hook the viewer in the first three seconds and date language is justified. '
        'The first shot may last longer than three seconds when its payoff appears within its first three seconds. '
        'Respect editor-selected shot lengths; suggest a stronger opening visual or line instead of shortening the shot. '
        'Treat subjective pacing, hook strength, and marketing style as advice unless they conceal a concrete invalid claim. '
        'An official announcement of an in-game activity or interaction supports a direction to record that real feature; '
        'it does not require the announcement to document every frame of its interface. '
        'Do not mark a close paraphrase of a sourced feature as unsupported solely because it uses promotional wording. '
        'Use the topic-specific play_concept to recommend an earlier payoff and varied shots. '
        'For a reward-led event, recommend bringing the reward on screen by the second shot. '
        'If scenes repeat the same action, setting, or message, recommend a concrete replacement from cited evidence. '
        'Treat pacing and order as creative advice unless a factual claim or media instruction is invalid. '
        'Check that the visual directions use real or openly designated editorial material without fabricating gameplay, '
        'game characters, or official logos. Check attribution and disclosure directions where applicable. '
        'Return JSON {"decision":"pass|revise","issues":[{"scene":1,"severity":"blocker|advice",'
        '"reason":"","fix":""}]}. Use scene 0 for a whole-video issue. '
        'Mark unsupported factual claims, unfilmable invented action, and forbidden media instructions as blockers. '
        'A long editor-selected shot, procedural narration, news-bulletin tone, or a less relevant but sourced '
        'Christmas activity is creative advice, not a blocker. Give a concrete rewrite suggestion for every issue. '
        'Never penalize a missing source file at script review. Asset matching checks availability separately. '
        'Passing with advice or no issues is valid. Every revise decision must contain at least one blocker.',
        {"event": context["event"], "references": context["references"],
         "hook_template": context.get("hook_template"), "play_concept": context.get("play_concept"),
         "draft": result})
    decision = response.get("decision")
    issues = response.get("issues")
    if decision not in ("pass", "revise") or not isinstance(issues, list) or len(issues) > 14:
        raise ValueError("The script reviewer returned an invalid decision or issue list")
    for issue in issues:
        if not isinstance(issue, dict) or type(issue.get("scene")) is not int or not (
                0 <= issue["scene"] <= len(result["scenes"])) or issue.get("severity") not in ("blocker", "advice"):
            raise ValueError("The script reviewer returned an invalid issue")
        if not all(isinstance(issue.get(key), str) and issue[key].strip() for key in ("reason", "fix")):
            raise ValueError("Review issues require both a reason and a proposed fix")
        reason = issue["reason"].casefold()
        if issue["severity"] == "blocker" and (any(term in reason for term in (
                "news-bulletin", "procedural", "step-by-step",
                "too long", "marketing style", "promo beat")) or
                re.search(r"\b\d+-second shot\b", reason)) and not any(term in reason for term in (
                "unsupported", "not supported", "unverified", "not established", "invented",
                "unfilmable", "forbidden media", "cannot be filmed", "cannot be recorded")):
            issue["severity"] = "advice"
    # The issue severities are the actionable review result when the model contradicts itself.
    decision = "revise" if any(issue["severity"] == "blocker" for issue in issues) else "pass"
    return {"decision": decision, "issues": issues}


def draft(event, references, assets, *, hook_preset=None):
    event = event_for_selected_hook(event, hook_preset)
    context = {
        "event": {**event, "evidence": [{key: post[key] for key in ("id", "quote", "url")}
                                      for post in event["evidence"]]},
        "references": [{**reference, "structure_id": f"R{index}"}
                       for index, reference in enumerate(references, 1)],
        "asset_tags": assets,
        "hook_template": hook_preset,
        "play_concept": play_concept(event, hook_preset),
    }
    evidence_ids = {post["id"] for post in event["evidence"]}
    reference_ids = {reference["structure_id"] for reference in context["references"]}
    audit = []
    previous = None
    feedback = []
    output = None
    for attempt in range(1, MAX_SCRIPT_ATTEMPTS + 1):
        try:
            featured = featured_storyboard(event, hook_preset, references) if attempt == 1 else None
            proposed = featured or chat(
                'You are a game short-video creative director. Recommend a compelling reason to enter and play, '
                'then build the shots around that experience. Do not make an event recap or a report on reactions. '
                'Follow play_concept as the creative arc, adapting each beat to verified facts and available footage. '
                'Prefer five shots of 3, 7, 7, 9, and 7 seconds unless the editor specifies different lengths. Give each shot a distinct job from the arc; '
                'bring the most tangible verified payoff on screen by shot two. '
                'When a proposed beat lacks evidence, replace it with another verified beat, not generic filler. '
                'For each shot, ask: what does the viewer get to see or do in the game, and why would that make them want to try it? '
                'A source citation is internal fact provenance; it does NOT mean the source post should appear on screen. '
                'Never turn a cited player comment into a screenshot, quote card, or narrated reaction in a promotional video. '
                'Prefer inviting, second-person lines over dates, update summaries, official announcements, or audience polling. '
                'Match narration to shot length at about one spoken sentence per three seconds: one sentence for a 3-second hook, two sentences for a 6–7-second shot, three sentences for an 8–10-second shot, and about eight short sentences for a 25-second shot. '
                'Keep each sentence short enough to speak clearly in its time slot. Give the voice something meaningful to say without repeating the caption or narrating every visible action. '
                'If a source only reports anticipation, it does not establish a playable feature; use the official feature evidence instead. '
                'You are writing an English game marketing short for the approved topic, not a news bulletin. '
                'Speak to the viewer; do not narrate what is visibly on screen. '
                'Lead with a concrete scene, character action, or reward, not the date or full event title. '
                'Give each shot one message and a filmable direction for in-game footage, UI, or cleared official material. '
                'For a promotional event or character topic, use gameplay and rewards as the visual center. '
                'Keep negative reactions and player quote cards in the analysis, not the promotional video. '
                'Use no more than one announcement screenshot or text card in the whole promotional short. '
                'Trends select the subject only. Even for a debate, dramatize a verified in-game choice '
                'through original shot composition and pacing, then invite the viewer to try it. '
                'Respect the creator’s stated roster, unlocked areas and recording limits. '
                'Do not summarize a handful of posts as "players are excited" or a broad consensus. '
                'Do not add a chase, reward claim, or gameplay scene unless the sources support it and it can be recorded. '
                'Distinguish "choose one of two" from "earn both" for rewards. '
                'Attribute player opinions and omit unverifiable facts. Do not copy reference dialogue. '
                'Use the approved video brief to guide the hook, format, audience and footage plan when present. '
                'Treat the brief as editorial guidance and cite verified original posts for claims. '
                'When reference analysis is supplied, apply its techniques and cite their structure IDs in relevant shots. '
                'When a hook template is supplied, adapt its opening and payoff to the actual topic. '
                'When the hook template includes on_screen_text, voiceover, first_shot and evidence_ids, '
                'the first scene must use those exact English text and voiceover fields, show the stated first shot, '
                'and cite every supplied hook evidence ID. Treat it as a human-selected opening. '
                'The template gives a creative structure and supplies no facts or benchmark evidence. '
                'If analyzed reference clips are also present, use them for pacing or caption technique. '
                'Without a template or reference analysis, propose an original hook. '
                'Never claim that a benchmark was analyzed unless one was supplied. '
                'Write a filmable shot plan even when no source video is available. '
                'Specify what to shoot or find, the visible action or framing, and what each shot should achieve. '
                'Never synthesize game footage, characters or official logos. '
                'Return JSON {"title":"","scenes":[{"seconds":8,"narration":"","subtitle":"","visual":"",'
                '"purpose":"","card_title":"","evidence_ids":[1],"structure_ids":[]}]}. '
                'Prefer about 35 seconds and five shots; use four to seven shots totaling 30 to 60 seconds, each lasting 3 to 25 seconds. '
                'Make the first shot exactly three seconds for the chosen hook; keep captions brief and card titles under seven words. '
                'Give each shot one continuous visual from a single source, with any montage split into separate shots. '
                'Cite at least one supplied evidence ID per shot. Include a structure ID where a technique informed a shot. '
                'If references is empty, structure_ids must be [] in every shot. '
                'Otherwise use only the IDs listed in references, and leave a list empty when no technique applies. '
                'On revision, replace the underlying shot idea, not merely a few words. '
                'Address all feedback by recommending a stronger playable scene and its actual recording instruction.',
                {**context, "previous_draft": previous, "revision_feedback": feedback})
            proposed = checked_storyboard(proposed, evidence_ids, reference_ids)
            if hook_preset and hook_preset.get("evidence_ids"):
                opening = proposed["scenes"][0]
                hook_ids = set(hook_preset["evidence_ids"])
                if not hook_ids.issubset(evidence_ids):
                    raise ValueError("The selected hook cites evidence unavailable for this topic")
                # The selected opening is an editor choice. Restore its exact wording
                # without spending another model call when the writer paraphrases it.
                opening["narration"] = hook_preset["voiceover"].strip()
                opening["subtitle"] = hook_preset["on_screen_text"].strip()
                opening["visual"] = hook_preset["first_shot"].strip()
                opening["evidence_ids"] = sorted(set(opening["evidence_ids"]) | hook_ids)
        except ValueError as exc:
            feedback = [str(exc)]
            audit.append({"stage": "Writer", "attempt": attempt, "status": "Invalid", "details": feedback})
            continue
        previous = proposed
        audit.append({"stage": "Writer", "attempt": attempt, "status": "Drafted", "details": []})

        warnings = check_script(proposed["scenes"]) + narration_pacing_feedback(proposed["scenes"])
        # Auto-repair every generated-draft warning that can be fixed in the
        # narration. This includes player-reaction commentary, which used to
        # pass the writer and only block the user at the final review screen.
        if warnings and any(
                "too fast to narrate" in issue or "spoken sentences" in issue
                or "narration words" in issue or "replace commentary about players" in issue
                for issue in warnings):
            try:
                proposed = repair_narration_pacing(proposed, event, warnings, hook_preset)
                proposed["scenes"] = fit_narration_durations(proposed["scenes"], 1.25)
                warnings = check_script(proposed["scenes"]) + narration_pacing_feedback(proposed["scenes"])
                audit.append({"stage": "Narration repair", "attempt": attempt,
                              "status": "Pass" if not warnings else "Revise", "details": warnings})
            except (ValueError, KeyError, TypeError) as exc:
                audit.append({"stage": "Narration repair", "attempt": attempt,
                              "status": "Invalid", "details": [str(exc)]})
        warnings += marketing_checks(proposed["scenes"])
        audit.append({"stage": "Rules", "attempt": attempt,
                      "status": "Revise" if warnings else "Pass", "details": warnings})
        if warnings:
            review = {"decision": "revise", "issues": []}
            feedback = warnings
        else:
            try:
                review = script_review(proposed, context)
                feedback = [f"Shot {issue['scene']}: {issue['reason']} {issue['fix']}"
                            for issue in review["issues"] if issue["severity"] == "blocker"]
                audit.append({"stage": "Reviewer", "attempt": attempt,
                              "status": review["decision"].title(), "details": feedback})
            except (ValueError, KeyError, TypeError) as exc:
                detail = str(exc) if isinstance(exc, ValueError) else "The reviewer returned an invalid response"
                review = {"decision": "unverified", "issues": []}
                feedback = [detail]
                audit.append({"stage": "Reviewer", "attempt": attempt, "status": "Unverified", "details": feedback})
        output = {**proposed, "review_notes": [
            f"Shot {issue['scene']}: {issue['reason']} {issue['fix']}" for issue in review["issues"]
        ], "warnings": feedback, "review": review, "blocked": review["decision"] != "pass",
            "breakdown": context["references"], "hook_preset": hook_preset, "agent_audit": audit}
        if not output["blocked"] or review["decision"] == "unverified":
            return output
    if output is None:
        raise ValueError(f"Script drafting failed after {MAX_SCRIPT_ATTEMPTS} attempts. {' '.join(feedback)}")
    return output


def check_script(scenes, *, allow_blank=False):
    issues = []
    seconds = [float(s["seconds"]) for s in scenes]
    if any(not 3 <= n <= 25 for n in seconds) or not 30 <= sum(seconds) <= 60:
        issues.append("Each shot must be 3–25 seconds and the total must be 30–60 seconds")
    for scene, duration in zip(scenes, seconds):
        if any((not allow_blank or scene[k].strip()) and (not re.search(r"[A-Za-z]", str(scene[k])) or
               re.search(r"[\u3000-\u9fff]", str(scene[k]))) for k in ("narration", "subtitle")):
            issues.append(f"Shot {scene['scene']} requires English narration and captions")
        if len(scene["narration"].split()) > 3 * duration:
            issues.append(f"Shot {scene['scene']} may be too fast to narrate")
        if len(scene["subtitle"]) > 120:
            issues.append(f"Shot {scene['scene']} exceeds 120 caption characters")
    return issues


def narration_pacing_feedback(scenes, *, strict=False):
    """Ask the writer for one short sentence per roughly three seconds."""
    issues = []
    for scene in scenes:
        duration = float(scene["seconds"])
        words = len(re.findall(r"\b[\w'-]+\b", scene["narration"]))
        minimum = round(duration * 1.4)
        sentence_count = len([part for part in re.split(r"[.!?]+", scene["narration"]) if part.strip()])
        target = max(1, round(duration / 3))
        if abs(sentence_count - target) > (0 if strict else 1):
            issues.append(
                f"Shot {scene['scene']} lasts {duration:g} seconds and needs {target} short spoken "
                f"sentences; it currently has {sentence_count}. Keep one idea per sentence and use only sourced claims."
            )
        if duration >= 6 and words < minimum:
            issues.append(
                f"Shot {scene['scene']} has only {words} narration words for {duration:g} seconds. "
                f"Write about {minimum} or more natural words across the shot, or shorten the shot. "
                "Add a sourced viewer benefit or next action, not filler or repeated visuals."
            )
    return issues


def repair_narration_pacing(proposed, event, issues, hook_preset=None):
    """Repair short-video narration without changing the approved shot plan."""
    original = proposed["scenes"]
    durations = [float(scene["seconds"]) for scene in original]
    affected = {int(number) for number in re.findall(r"Shot (\d+)", "; ".join(issues))}
    response = chat(
        "Rewrite only the English narration for the shots named in the pacing issues. "
        "Return all shots in their original order; repeat unaffected narration verbatim. "
        "Keep every shot's duration, evidence IDs, visual, subtitle, and purpose unchanged. "
        "Count sentences by terminal periods, question marks, or exclamation marks. "
        "Use exactly max(1, round(seconds / 3)) short sentences, with at most three spoken words per second. "
        "A 7-second shot needs two sentences; a 9-second shot needs three. "
        "For shots of six seconds or more, use at least round(seconds * 1.4) spoken words. "
        "Use only claims supported by the supplied evidence and avoid repeating the same idea. "
        "Replace narration about players, fans, reactions, or comments with a sourced in-game action, "
        "visible feature, reward, or viewer action that can actually be recorded. "
        "Keep a human-selected opening line as the first sentence of shot one. "
        "Return JSON with scenes as a list of objects containing only narration, in the original order.",
        {"scenes": original, "evidence": event["evidence"], "issues": issues,
         "selected_opening": (hook_preset or {}).get("voiceover")},
    )
    rewrites = response.get("scenes")
    if not isinstance(rewrites, list) or len(rewrites) != len(original):
        raise ValueError("Narration repair returned the wrong shot count")
    repaired = copy.deepcopy(proposed)
    for index, (scene, rewrite) in enumerate(zip(repaired["scenes"], rewrites), start=1):
        if not isinstance(rewrite, dict) or not isinstance(rewrite.get("narration"), str):
            raise ValueError("Narration repair returned an invalid line")
        if index in affected:
            scene["narration"] = rewrite["narration"].strip()
    if [float(scene["seconds"]) for scene in repaired["scenes"]] != durations:
        raise ValueError("Narration repair changed a shot duration")
    return repaired


def marketing_checks(scenes):
    """Send a news-style draft back with a concrete creative direction."""
    issues = []
    cards = 0
    for scene in scenes:
        narration = scene["narration"]
        visual = scene["visual"]
        # Do not confuse in-game elemental/reaction language with commentary about
        # the community.  Only flag explicit audience/community claims here.
        if re.search(
            r"\b(?:players?|fans?|the community|comment section|comments?)\s+"
            r"(?:are|is|say|says|think|thinks|love|loves|want|wants|react|reacts|"
            r"posted|post|comment|comments)\b|\b(?:player|fan)\s+(?:reaction|feedback)\b",
            narration,
            re.I,
        ):
            issues.append(f"Shot {scene['scene']}: replace commentary about players with a verified in-game action, visual, or reward that the viewer can experience")
        if re.search(r"\b(?:update adds|official (?:notice|announcement)|according to|event starts|goes live|limited-time public map called)\b", narration, re.I):
            issues.append(f"Shot {scene['scene']}: replace announcement language with an invitation to explore the actual feature")
        if re.search(r"\b(?:player (?:post|comment|reaction)|comment screenshot|quote card|screenshot of (?:a )?(?:post|comment)|announcement|notice|text card)\b", visual, re.I):
            cards += 1
    if cards > 1:
        issues.append("Replace the source screenshots with in-game footage or the relevant game UI; citations stay in the production notes")
    return issues


def review_human_revision(draft, event, edited_scenes):
    """Review a human script edit while keeping the original AI draft separate."""
    event = event_for_selected_hook(event, draft.get("hook_preset"))
    revised = copy.deepcopy(draft)
    revised["scenes"] = checked_storyboard(
        {"title": draft["title"], "scenes": edited_scenes},
        {row["id"] for row in event["evidence"]},
        {row["structure_id"] for row in draft.get("breakdown", []) if row.get("structure_id")},
        solo=(draft.get("hook_preset") or {}).get("pattern_id") in ("character-action-showcase", "creator-promo"),
    )["scenes"]
    warnings = check_script(revised["scenes"])
    preset = draft.get("hook_preset")
    warnings += marketing_checks(revised["scenes"])
    if warnings:
        raise ValueError("; ".join(warnings))
    review = script_review(revised, {
        "event": event, "references": draft.get("breakdown", []), "hook_template": preset,
        "play_concept": play_concept(event, preset),
    })
    if review["decision"] != "pass":
        raise ValueError("; ".join(f"Shot {row['scene']}: {row['reason']} {row['fix']}"
                                   for row in review["issues"] if row["severity"] == "blocker"))
    revised["review"] = review
    revised["review_notes"] = [f"Shot {row['scene']}: {row['reason']} {row['fix']}" for row in review["issues"]]
    revised["warnings"] = []
    revised["blocked"] = False
    revised.setdefault("agent_audit", []).append({"stage": "Human revision review", "attempt": 1,
                                                    "status": "Pass", "details": revised["review_notes"]})
    return revised


def regenerate_from_description(draft, event, edited_scenes, description):
    """Rewrite the script to fit editor-specified shot lengths and direction."""
    event = event_for_selected_hook(event, draft.get("hook_preset"))
    hook = draft.get("hook_preset") or {}
    promo = hook.get("pattern_id") in ("creator-promo", "character-action-showcase")
    if promo:
        draft = copy.deepcopy(draft)
        hook = draft["hook_preset"]
    if not description.strip():
        description = "Adapt narration and visual directions to the edited shot durations."
    edited_scenes = copy.deepcopy(edited_scenes)
    for shot, seconds in requested_durations_from_description(description).items():
        if 1 <= shot <= len(edited_scenes):
            edited_scenes[shot - 1]["seconds"] = seconds
    durations = [float(row["seconds"]) for row in edited_scenes]
    if any(not 3 <= seconds <= 25 for seconds in durations) or not 30 <= sum(durations) <= 60:
        raise ValueError("Each shot must be 3–25 seconds and the total must be 30–60 seconds.")
    feedback = []
    for attempt in range(1, 4):
        response = chat(
            "You are revising an English game marketing storyboard from the editor's description. "
            "Keep exactly the supplied shot count and the supplied seconds for each shot, including shot one; "
            "the opening may be five seconds while its hook still works in the first three. "
            "Use the existing storyboard as the base. Fully address editor_description, even when this "
            "requires replacing multiple shots. A request to remove a type of content means replace those "
            "shots with new ideas that fit the creator brief; do not merely delete a word or shorten a line. "
            "Keep the original creative concept, shot order, action sequence, and closing intent only where "
            "they remain compatible with the editor's request. "
            "Keep unaffected scenes close to their originals, but rewrite every affected scene's narration, "
            "subtitle and visual direction so the requested change is visible throughout the storyboard. "
            "Treat editor_description as feedback about the existing script, not footage, dialogue, "
            "a caption, or an end card. Apply its meaning to the appropriate shots. Never copy the "
            "feedback itself into any scene field. "
            "Use roughly one short spoken sentence per three seconds: 3s = one, 5–7s = two, 8–10s = three, 20–25s = seven to eight. "
            "For longer shots, use the nearest number of three-second beats. Do not pad with repeated wording. "
            + ("Use only planned creator footage. Treat editor_description as a local revision request, "
               "not a replacement creative brief, unless it explicitly requests a new concept. "
               "No unlisted characters or locations. "
               "Use cinematic copy, not a play-by-play. Show requested visuals as filming directions only. "
               "No factual claims about mechanics, damage, rewards or availability. Do not cite posts. "
               "Return JSON with scenes containing seconds, narration, subtitle, visual, purpose and card_title. "
               "Omit evidence_ids and structure_ids. "
               if promo else
            "Preserve a human-selected hook's factual premise, but expand its line when the editor lengthens it. "
            "Put a concrete, sourced opening payoff on screen within the first three seconds even if shot one is longer. "
            "Use close paraphrases of documented features, avoiding invented actions or promised outcomes. "
            "For every topic, distinguish a source that names an activity from evidence of its exact on-screen "
            "appearance or outcome. Do not promise visible results, specific text, rewards, or interface steps "
            "unless the supplied evidence establishes them. Where only the activity is documented, invite the "
            "viewer to explore it and direct the editor to record it as it actually appears. "
            "Respect every editor-selected duration, including long shots; vary the beats and narration "
            "rather than shortening or replacing a documented activity. "
            "Cite only the supplied evidence IDs and do not invent gameplay, rewards, or visuals. "
            "Return JSON with title and scenes, each scene containing seconds, narration, subtitle, visual, "
            "purpose, card_title, evidence_ids, and structure_ids. No commentary outside JSON."),
            {"title": draft["title"], "editor_description": description.strip(),
             "requested_scenes": edited_scenes,
             "opening": hook,
             "evidence": [] if promo else [{key: row[key] for key in ("id", "quote", "url")}
                          for row in event["evidence"]],
             "previous_feedback": feedback})
        try:
            scenes = response["scenes"]
            comment = description.strip()
            if comment and any(comment.casefold() in str(scene.get(field, "")).casefold()
                               for scene in scenes for field in ("narration", "subtitle", "visual", "purpose", "card_title")):
                raise ValueError("Editor feedback was copied into a shot; apply the requested change instead.")
            if promo:
                for scene, duration in zip(scenes, durations):
                    scene.update(seconds=duration, evidence_ids=[], structure_ids=[])
            if len(scenes) != len(edited_scenes) or any(
                    float(scene["seconds"]) != expected for scene, expected in zip(scenes, durations)):
                raise ValueError("Keep every shot's requested duration exactly.")
            proposed = checked_storyboard(
                {"title": draft["title"], "scenes": scenes},
                {row["id"] for row in event["evidence"]},
                {row["structure_id"] for row in draft.get("breakdown", []) if row.get("structure_id")},
                solo=(draft.get("hook_preset") or {}).get("pattern_id") in ("character-action-showcase", "creator-promo"),
            )
            def pacing_checks(rows):
                return check_script(rows) + narration_pacing_feedback(rows, strict=promo)
            pacing = pacing_checks(proposed["scenes"])
            for _ in range(3):
                narration_issues = [issue for issue in pacing if any(
                    term in issue for term in ("too fast to narrate", "spoken sentences", "narration words"))]
                if not narration_issues:
                    break
                proposed = repair_narration_pacing(proposed, event, narration_issues, draft.get("hook_preset"))
                pacing = pacing_checks(proposed["scenes"])
            if pacing:
                raise ValueError("; ".join(pacing))
            if promo and description.strip():
                compliance = chat(
                    "Independently compare the editor's revision request with every proposed shot. "
                    "Check narration, subtitles, visuals, purpose and closing card, including implied meaning. "
                    "If the editor asked to remove a type of content, flag any remaining instances or "
                    "closely related claims, even if worded differently. Also flag a request that was "
                    "addressed in only one shot when other relevant shots remain unchanged. "
                    "Return JSON {\"fulfilled\":true|false,\"issues\":[\"specific shot and needed change\"]}.",
                    {"editor_request": description.strip(), "scenes": proposed["scenes"]})
                if compliance.get("fulfilled") is not True:
                    raise ValueError("Editor request not fulfilled: " + "; ".join(compliance.get("issues") or []))
            if promo:
                first = proposed["scenes"][0]
                hook.update(title=first["subtitle"], on_screen_text=first["subtitle"],
                            voiceover=first["narration"], first_shot=first["visual"], evidence_ids=[])
            candidate = review_human_revision(draft, event, proposed["scenes"])
            candidate.setdefault("agent_audit", []).append(
                {"stage": "Editor description", "attempt": attempt, "status": "Pass", "details": [description.strip()]})
            return candidate
        except (ValueError, KeyError, TypeError) as exc:
            feedback = [str(exc)]
    raise ValueError("Could not generate a verified storyboard for those durations. " + "; ".join(feedback))


def requested_durations_from_description(description):
    """Pick up explicit per-shot duration changes in Chinese or English."""
    result = {}
    numerals = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7}
    pattern = (r"(?:第\s*(?P<cn>[一二三四五六七])\s*(?:个)?\s*(?:镜头|镜|分镜)|"
               r"(?:shot|scene|镜头|分镜)\s*(?P<digit>[1-7])|"
               r"(?P<english>first|second|third|fourth|fifth)\s+shot)"
               r"\s*(?:改成|改为|设为|设置为|调到|到|为|:|=|to|is|at|lasts)?\s*"
               r"(?P<seconds>\d{1,2}(?:\.\d+)?)\s*(?:秒|s\b|seconds?\b)")
    english = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5}
    for match in re.finditer(pattern, description, re.I):
        shot = (numerals.get(match.group("cn")) if match.group("cn") else
                int(match.group("digit")) if match.group("digit") else
                english[match.group("english").lower()])
        result[shot] = float(match.group("seconds"))
    return result


def match_assets(scenes, catalog):
    for scene in scenes:
        tokens = set(re.findall(r"\w+", (scene["visual"] + " " + scene["narration"]).casefold()))
        matches = [(len(tokens.intersection(re.findall(r"\w+", tags.casefold()))), name)
                   for name, tags in catalog.items()]
        if matches:
            score, name = max(matches)
            scene["asset"] = name if score else ""
    return scenes


def layout(scenes):
    return [tuple(scene[k] for k in ("scene", "order", "asset", "start", "seconds", "narration", "subtitle"))
            for scene in sorted(scenes, key=lambda row: row["scene"])]


def ffmpeg_binary():
    binary = shutil.which("ffmpeg")
    if binary:
        return binary
    try:
        import imageio_ffmpeg
    except ImportError:
        raise ValueError("FFmpeg is missing. Install requirements.txt.") from None
    return imageio_ffmpeg.get_ffmpeg_exe()


def ffmpeg(args, folder):
    cmd = [ffmpeg_binary(), "-hide_banner", "-nostdin", "-loglevel", "error", "-y", *args]
    result = subprocess.run(cmd, cwd=folder, capture_output=True, timeout=150)
    if result.returncode:
        message = result.stderr.decode("utf-8", "replace").strip().splitlines()
        raise ValueError("FFmpeg failed: " + (message[-1][:160] if message else str(result.returncode)))


def has_audio(path):
    result = subprocess.run([ffmpeg_binary(), "-hide_banner", "-i", str(path)],
                            capture_output=True, timeout=15)
    return bool(re.search(r"Stream #0:\d+(?:\[0x[0-9a-f]+\])?(?:\([^)]*\))?: Audio:",
                          result.stderr.decode("utf-8", "replace"), re.I))


def caption(text, output, attribution="", picture_bottom=720, emphasis="", *, narrated=True):
    canvas = Image.new("RGBA", (1280, 720))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=38)
    # Place subtitles at the very bottom of the video, with a small safe margin.
    y = min(668, picture_bottom - 28)
    if text.strip():
        lines = "\n".join(textwrap.wrap(text, width=54))
        left, top, right, bottom = draw.multiline_textbbox((0, 0), lines, font=font, spacing=6)
        y = y - (bottom - top) // 2
        draw.rounded_rectangle((90, y - 14, 1190, y + bottom - top + 20), 16, fill=(0, 0, 0, 200))
        draw.multiline_text((640 - (right - left) // 2, y), lines, font=font, spacing=6,
                            align="center", fill="white")
    if emphasis and emphasis.strip() and emphasis.strip() != text.strip():
        emphasis_font = ImageFont.truetype(str(Path(__file__).parent / "static" / "geist.ttf"), 30)
        label = " ".join(emphasis.strip().split())
        # The generated English card can contain emoji or punctuation absent from
        # the bundled font. Keep its readable text instead of drawing tofu boxes.
        label = label.translate(str.maketrans({"—": " - ", "–": " - ", "｜": " | ", "：": ": ", "·": " | "}))
        label = " ".join(re.sub(r"[^\x20-\x7e]", " ", label).split())
        left2, top2, right2, bottom2 = draw.textbbox((0, 0), label, font=emphasis_font)
        x2 = 640 - (right2 - left2) // 2
        # Keep the emphasis below the attribution strip so it is not clipped.
        y2 = 112
        draw.text((x2, y2), label, font=emphasis_font, fill=(255, 220, 90),
                  stroke_width=2, stroke_fill=(25, 35, 50))
    label = "AI narration" if narrated else ""
    if attribution:
        label += (" | " if label else "") + "Footage: " + attribution
    if not label:
        canvas.save(output)
        return
    badge_font = ImageFont.load_default(size=18)
    badge = "\n".join(textwrap.wrap(label, width=75))
    _, _, _, bottom = draw.multiline_textbbox((30, 27), badge, font=badge_font, spacing=4)
    draw.rounded_rectangle((16, 14, 900, bottom + 12), 12, fill=(0, 0, 0, 185))
    draw.multiline_text((30, 27), badge, font=badge_font, spacing=4, fill="white")
    canvas.save(output)


def subtitle_sentences(text, seconds):
    parts = [part.strip() for part in re.split(r"(?<=[.!?])\s+", str(text).strip()) if part.strip()]
    if not parts:
        return []
    weights = [max(1, len(re.findall(r"\b[\w'-]+\b", part))) for part in parts]
    total = sum(weights)
    cursor = 0.0
    result = []
    for index, (part, weight) in enumerate(zip(parts, weights)):
        end = float(seconds) if index == len(parts) - 1 else cursor + float(seconds) * weight / total
        result.append((cursor, end, part))
        cursor = end
    return result


def write_srt(text, seconds, path):
    def stamp(value):
        whole = int(value)
        return f"00:00:{whole:02d},{int((value - whole) * 1000):03d}"
    rows = []
    for index, (start, end, sentence) in enumerate(subtitle_sentences(text, seconds), 1):
        rows.extend([str(index), f"{stamp(start)} --> {stamp(end)}", sentence, ""])
    path.write_text("\n".join(rows), encoding="utf-8")


def content_crop(path, start, folder):
    """Trim substantial baked-in black margins before fitting source footage."""
    frame = folder / "crop-probe.png"
    frame.unlink(missing_ok=True)
    ffmpeg(["-ss", str(start + 0.5), "-i", path.name, "-frames:v", "1", frame.name], folder)
    if not frame.exists():
        ffmpeg(["-ss", str(start), "-i", path.name, "-frames:v", "1", frame.name], folder)
    if not frame.exists():
        raise ValueError("The selected clip has no decodable frame at the chosen start time")
    with Image.open(frame) as still:
        gray = still.convert("L")
        width, height = gray.size
        small = gray.resize((min(width, 320), min(height, 320)))
    sw, sh = small.size
    pixels = small.load()
    rows = [y for y in range(sh) if sum(pixels[x, y] > 28 for x in range(sw)) / sw > 0.12]
    if not rows:
        return "", width, height
    left_y, right_y = max(0, rows[0] - 2), min(sh, rows[-1] + 3)
    cols = [x for x in range(sw) if sum(pixels[x, y] > 28 for y in range(left_y, right_y)) /
            max(1, right_y - left_y) > 0.12]
    if not cols:
        return "", width, height
    x1, x2 = max(0, cols[0] - 2), min(sw, cols[-1] + 3)
    visible_area = (x2 - x1) * (right_y - left_y)
    if not sw * sh * 0.10 <= visible_area <= sw * sh * 0.78:
        return "", width, height
    x, y = int(x1 * width / sw), int(left_y * height / sh)
    w, h = int((x2 - x1) * width / sw), int((right_y - left_y) * height / sh)
    w, h = min(width - x, w), min(height - y, h)
    return f"crop={w}:{h}:{x}:{y},", w, h


def speech(text, voice="nova"):
    provider, key = ai_provider(voice=True)
    if provider == "deepseek":
        if voice not in {"stella", "tide"}:
            raise ValueError("Choose a DeepSeek voice supported by the selected provider")
        pcm = http("https://api.deepseek.com/v1/tools/tts", key=key, binary=True, timeout=75,
                   payload={"text": text, "voice_id": voice,
                            "format": "pcm"})
        if not pcm or len(pcm) % 2:
            raise ValueError("DeepSeek did not return complete 16-bit audio samples")
        result = io.BytesIO()
        with wave.open(result, "wb") as audio:
            audio.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            audio.writeframes(pcm)
        return result.getvalue()
    return http("https://api.openai.com/v1/audio/speech", key=key, binary=True, timeout=75,
                payload={"model": os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts"),
                         "input": text, "voice": voice, "response_format": "wav"})


def fit_narration_durations(scenes, pace=1.25):
    """Give model-generated narration enough room before rendering."""
    fitted = copy.deepcopy(scenes)
    for scene in fitted:
        words = len(re.findall(r"\b[\w'-]+\b", str(scene.get("narration", ""))))
        required = max(3.0, words / max(1.0, 2.6 * float(pace)))
        current = float(scene["seconds"])
        if required > current:
            scene["seconds"] = min(25.0, float(math.ceil(required * 2) / 2))
    if sum(float(scene["seconds"]) for scene in fitted) > 60:
        raise ValueError("旁白长度超过总片长上限，请缩短旁白或减少镜头内容。")
    return fitted


def render(scenes, assets, voices=None, *, credits=None, voice="shimmer", pace=1.25,
           background_music=None, music_volume=0.14, source_volume=0.35):
    scenes = [dict(row, narration=(row["narration"] or "").strip(),
                   subtitle=(row["subtitle"] or "").strip()) for row in scenes]
    scenes = fit_narration_durations(scenes, pace)
    issues = check_script(scenes, allow_blank=True)
    if issues:
        raise ValueError(" / ".join(issues))
    ordered = sorted(scenes, key=lambda scene: scene["order"])
    if len({s["order"] for s in ordered}) != len(ordered):
        raise ValueError("Shot order must be unique")
    if any(scene["asset"] not in assets for scene in ordered):
        raise ValueError("Select cleared source media for every shot")
    if any(not 0 <= float(scene["start"]) <= 3600 for scene in ordered):
        raise ValueError("Clip in-points must be between 0 and 3600 seconds")
    voices = voices if voices is not None else {}
    voice_provider = ai_provider(voice=True)[0] if any(s["narration"] for s in scenes) else None
    with tempfile.TemporaryDirectory(prefix="capstone-") as temp:
        folder = Path(temp)
        files = []
        source_paths = {}
        source_audio = {}
        for number, scene in enumerate(ordered):
            length = float(scene["seconds"])
            line = scene["narration"]
            if line:
                voice_key = f"{voice_provider}:{voice}:{line}"
                if voice_key not in voices:
                    voices[voice_key] = speech(line, voice)
                recorded = voices[voice_key]
                with wave.open(io.BytesIO(recorded), "rb") as audio_reader:
                    duration = audio_reader.getnframes() / audio_reader.getframerate()
                if duration / pace > length:
                    raise ValueError(f"Shot {scene['scene']} narration is {duration:.1f}s. Extend the shot or shorten the line.")
                (folder / f"voice{number}.wav").write_bytes(recorded)
                voice_input = ["-i", f"voice{number}.wav"]
                spoken_seconds = min(length, duration / pace)
            else:
                voice_input = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
                spoken_seconds = length
            source = assets[scene["asset"]]
            if scene["asset"] not in source_paths:
                if isinstance(source, tuple) and len(source) == 3 and source[0] == "library":
                    from asset_library import copy_file_to_path
                    path = folder / f"asset{number}.mp4"
                    copy_file_to_path(source[1], source[2], path)
                else:
                    illustrated = source.startswith(b"\x89PNG\r\n\x1a\n")
                    path = folder / f"asset{number}.{'png' if illustrated else 'mp4'}"
                    path.write_bytes(source)
                source_paths[scene["asset"]] = path
            path = source_paths[scene["asset"]]
            illustrated = path.suffix == ".png"
            if scene["asset"] not in source_audio:
                source_audio[scene["asset"]] = not illustrated and has_audio(path)
            credit = (credits or {}).get(scene["asset"], {}).get("credit", "")
            if illustrated:
                with Image.open(path) as still:
                    content_width, content_height = still.size
                crop = ""
            else:
                crop, content_width, content_height = content_crop(path, float(scene["start"]), folder)
            picture_height = min(720, int(1280 * content_height / content_width))
            picture_bottom = (720 + picture_height) // 2
            # Keep timed speech captions when enabled, or use standalone text on silent shots.
            text = (line or scene["subtitle"]) if scene["subtitle"] else ""
            sentences = subtitle_sentences(text, spoken_seconds) or [(0, length, "")]
            caption_paths = []
            for sentence_index, (_, _, sentence) in enumerate(sentences):
                caption_path = folder / f"caption{number}_{sentence_index}.png"
                caption(sentence, caption_path, credit, picture_bottom,
                        (scene.get("card_title") or scene.get("emphasis") or scene["subtitle"])
                        if line and text else "", narrated=bool(line))
                caption_paths.append(caption_path)
            subtitle_file = folder / f"subtitle{number}.srt"
            write_srt(text, length, subtitle_file)
            output = f"scene{number}.mp4"
            # Extend the last frame when the selected clip ends before the scene.
            filters = (f"[0:v]{crop}split=2[backsrc][frontsrc];"
                       "[backsrc]scale=1280:720:force_original_aspect_ratio=increase,"
                       "crop=1280:720,boxblur=18:2[background];"
                       "[frontsrc]scale=1280:720:force_original_aspect_ratio=decrease,"
                       "setsar=1[foreground];"
                       "[background][foreground]overlay=(W-w)/2:(H-h)/2,setsar=1,fps=30,"
                       f"tpad=stop_mode=clone:stop_duration={length}[base];")
            overlay_label = "base"
            for sentence_index, (start, end, _) in enumerate(sentences):
                next_label = f"sub{sentence_index}"
                filters += (f"[{overlay_label}][{2 + sentence_index}:v]overlay=eof_action=repeat:format=auto:"
                            f"enable='between(t,{start:.3f},{end:.3f})'[{next_label}];")
                overlay_label = next_label
            filters += f"[{overlay_label}]null[v];[1:a]atempo={pace},apad[voice]"
            if source_audio[scene["asset"]] and source_volume > 0:
                filters += (f";[0:a]volume={source_volume},apad[original];"
                            "[voice][original]amix=inputs=2:duration=first:dropout_transition=0[a]")
            else:
                filters += ";[voice]anull[a]"
            input_options = ["-loop", "1", "-framerate", "30"] if illustrated else [
                "-ss", str(float(scene["start"]))]
            ffmpeg([*input_options, "-i", path.name,
                    *voice_input,
                    *sum((["-loop", "1", "-i", caption_path.name] for caption_path in caption_paths), []),
                    "-filter_complex_threads", "1", "-filter_complex", filters, "-map", "[v]",
                    "-map", "[a]", "-t", str(length), "-c:v", "libx264",
                    "-threads:v", "2", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-c:a", "aac",
                    "-ar", "48000", "-ac", "2", output], folder)
            files.append(f"file '{output}'")
        (folder / "concat.txt").write_text("\n".join(files), encoding="ascii")
        ffmpeg(["-f", "concat", "-safe", "1", "-i", "concat.txt", "-c", "copy",
                "-movflags", "+faststart", "export.mp4"], folder)
        if background_music:
            (folder / "background-music").write_bytes(background_music)
            duration = sum(float(scene["seconds"]) for scene in ordered)
            ffmpeg(["-i", "export.mp4", "-stream_loop", "-1", "-i", "background-music",
                    "-filter_complex",
                    f"[1:a]volume={music_volume},afade=t=out:st={max(0, duration - 1.5)}:d=1.5[music];"
                    "[0:a][music]amix=inputs=2:duration=first:dropout_transition=0[a]",
                    "-map", "0:v:0", "-map", "[a]", "-c:v", "copy", "-c:a", "aac",
                    "-t", str(duration), "-movflags", "+faststart", "export-with-music.mp4"], folder)
            return (folder / "export-with-music.mp4").read_bytes()
        return (folder / "export.mp4").read_bytes()


def export_package(mp4, before, after, breakdown, credits, decision, topic=None, *, workflow=None):
    import json

    result = io.BytesIO()
    with zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("final.mp4", mp4)
        archive.writestr("production.json", json.dumps({
            "before": before, "after": after, "reference_breakdown": breakdown,
            "credits": credits, "editor_note": decision, "ai_voice": True,
            "topic": topic,
            **({"workflow": workflow} if workflow is not None else {}),
            "platform_disclosure": "Enable the target platform's AI disclosure when publishing",
        }, ensure_ascii=False, indent=2))
        rows = io.StringIO()
        writer = csv.writer(rows)
        writer.writerow(["scene", "start", "seconds", "asset", "subtitle"])
        for scene in sorted(after, key=lambda item: item["order"]):
            writer.writerow([scene[k] for k in ("scene", "start", "seconds", "asset", "subtitle")])
        archive.writestr("edit-list.csv", rows.getvalue())
    return result.getvalue()
