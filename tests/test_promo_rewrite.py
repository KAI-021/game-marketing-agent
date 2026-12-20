import unittest
from unittest.mock import patch
import video


class PromoRevision(unittest.TestCase):
    def test_rewrite_without_post_ids(self):
        event = {"evidence": []}
        scenes = [dict(seconds=6, narration="Take aim and let the arrow fly.",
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
        scenes = [dict(seconds=6, narration="See the character move.", subtitle="In motion",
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

