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
                          {"decision": "pass", "issues": []}]) as chat:
            result = video.regenerate_from_description(draft, event, scenes, "Start with archery")
        self.assertTrue(all(s["evidence_ids"] == [] for s in result["scenes"]))
        self.assertEqual([s["seconds"] for s in result["scenes"]], [6] * 5)
        self.assertEqual(chat.call_args.args[1]["hook_template"]["editor_plan"], "Start with archery")
        self.assertNotIn("editor_plan", draft["hook_preset"])
        with self.assertRaisesRegex(ValueError, "unknown evidence"):
            video.checked_storyboard(result, set(), set())

