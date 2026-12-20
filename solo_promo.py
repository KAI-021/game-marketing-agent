"""Editable shooting plan. The creator must confirm actions against captured clips."""
import video


def build(event, preset, actions):
    hook = dict(preset, actions=actions, evidence_ids=[])
    beats = [
        (3, hook["voiceover"], hook["on_screen_text"], hook["first_shot"]),
        (6, "Start at the shoreline. Where would you go from here?", "At the water's edge",
         "Frame the character from behind at an accessible shoreline. Turn slowly toward the water."),
        (6, "Follow her from the side. Keep your eyes on her feet.", "Watch the footwork",
         "Track her crossing the lake from the side, keeping her feet in frame." if "lake" in actions
         else "Track her running along the bank from the side, keeping her feet in frame."),
        (6, "Take a breath. Pick your moment and let the arrow fly.", "Take aim",
         "From behind her shoulder, record the full bow draw, release and follow-through.") if "bow" in actions else
        (6, "Close the distance. Watch how she shifts from running to attacking.", "Into the attack",
         "Follow her run into a basic attack from a low side angle."),
        (6, "Catch the moment everything changes. Which look do you like better?", "Before and after",
         "Hold the camera still through the transformation. Keep both forms visible in sequence.") if "form" in actions else
        (6, "Now watch the finish. Notice the pause before she moves again.", "The finishing touch",
         "Film a complete basic attack from the front, holding on the return to idle."),
        (6, "One character, one shoreline. Where will you go in Genshin Impact?", "Genshin Impact",
         "Pull back to a wide view of the same shore as she runs out of frame."),
    ]
    plan = video.checked_storyboard({"title": "Genshin Impact | One Shoreline", "scenes": [
        dict(seconds=seconds, narration=line, subtitle=caption, visual=shot, purpose=caption,
             card_title="", evidence_ids=[], structure_ids=[]) for seconds, line, caption, shot in beats
    ]}, set(), set(), solo=True)
    issues = video.check_script(plan["scenes"]) + video.marketing_checks(plan["scenes"])
    if issues:
        raise ValueError(" / ".join(issues))
    review = video.script_review(plan, dict(event=event, references=[], hook_template=hook,
        play_concept="One character in an accessible area. Only selected actions. Verify visuals against own footage."))
    notes = [f"Shot {i['scene']}: {i['reason']} {i['fix']}" for i in review["issues"]]
    return dict(plan, hook_preset=hook, breakdown=[], review=review, review_notes=notes,
                warnings=notes if review["decision"] != "pass" else [], blocked=review["decision"] != "pass",
                agent_audit=[dict(stage="Solo promo review", attempt=1, status=review["decision"], details=notes)])
