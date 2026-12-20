import unittest
from unittest.mock import patch
import video


class PromoRevision(unittest.TestCase):
    def test_rewrite_without_post_ids(self):
        event = {"evidence": []}
        scenes = [dict(seconds=6, narration="Take aim with the bow. Let the arrow fly.",
                       subtitle="Take aim", purpose="Opening", visual="Film the bow.")
                  for _ in range(5)]
        scenes[1]["evidence_ids"] = [999]
        draft = dict(title="Test", hook_preset=dict(pattern_id="creator-promo", brief={}))
        with patch.object(video, "chat", side_effect=[{"scenes": [dict(s, seconds=10) for s in scenes]},
                          {"fulfilled": True, "issues": []}, {"decision": "pass", "issues": []}]) as chat:
            result = video.regenerate_from_description(draft, event, scenes, "Start with archery")
        self.assertTrue(all(s["evidence_ids"] == [] for s in result["scenes"]))
        self.assertEqual([s["seconds"] for s in result["scenes"]], [6] * 5)
        self.assertNotIn("editor_plan", chat.call_args.args[1]["hook_template"])
        self.assertNotIn("editor_plan", draft["hook_preset"])
        with self.assertRaisesRegex(ValueError, "unknown evidence"):
            video.checked_storyboard(result, set(), set())

    def test_feedback_is_a_local_revision_not_a_new_brief(self):
        scenes = [dict(seconds=6, narration="Watch the character move. Follow the next step.", subtitle="In motion",
                       purpose="Showcase", visual="Film the existing action.") for _ in range(5)]
        draft = dict(title="Test", scenes=scenes,
                     hook_preset=dict(pattern_id="creator-promo", title="Original concept"))
        with patch.object(video, "chat", side_effect=[{"scenes": scenes},
                          {"fulfilled": True, "issues": []}, {"decision": "pass", "issues": []}]) as chat:
            video.regenerate_from_description(draft, {"evidence": []}, scenes,
                                              "Introduce the subject by name in the opening.")
        prompt, context = chat.call_args_list[0].args
        self.assertIn("Fully address editor_description", prompt)
        self.assertIn("Keep the original creative concept", prompt)
        self.assertEqual(context["editor_description"],
                         "Introduce the subject by name in the opening.")
        self.assertNotIn("editor_plan", context["opening"])


    def test_timed_promo_retries_single_line_and_preserves_opening(self):
        import promo_timing
        rows = [dict(scene=i, evidence_ids=[], seconds=n, narration="Watch her transform.", subtitle="Watch closely.",
                     visual="Film the transformation.", purpose="Reveal")
                for i, n in enumerate([3, 9, 6, 6, 6, 6], 1)]
        draft = dict(title="Ice", scenes=rows, hook_preset=dict(pattern_id="creator-promo"))
        beats = [dict(line=line, visual=cue) for line, cue in [
            ("She steps onto the lake.", "Track the step."),
            ("Frost spreads beneath her boots.", "Close up on the ice."),
            ("Who needs a bridge anymore?", "Reveal the full path.")]]
        shots = [dict(beats=beats[:n], subtitle="Watch the ice.") for n in [1,3,2,2,2,2]]
        self.assertTrue(promo_timing.needs_timing(rows))
        with patch.object(video, "chat", side_effect=[
                {"shots": [shots[0]] * 6}, {"shots": shots}, {"decision": "pass", "issues": []}]) as chat:
            result = promo_timing.adapt(draft, {"evidence": []}, rows)
        self.assertIn("Shot 2 needs exactly 3 beats", chat.call_args_list[1].args[1]["feedback"])
        scenes = result["scenes"]
        self.assertEqual([s["seconds"] for s in scenes], [3,9,6,6,6,6])
        self.assertEqual([len(video.subtitle_sentences(s["narration"], s["seconds"])) for s in scenes],
                         [1,3,2,2,2,2])
        self.assertEqual(scenes[0]["narration"], rows[0]["narration"])
        self.assertEqual(scenes[0]["visual"], rows[0]["visual"])
        self.assertIn("6.00–9.00s Reveal", scenes[1]["visual"])
        self.assertEqual(rows[1]["narration"], "Watch her transform.")
