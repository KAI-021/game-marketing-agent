import copy
import unittest
from unittest.mock import patch

import video
from hook_patterns import christmas_skin_lineup_topic, default_hooks


class StoryboardRegenerationTests(unittest.TestCase):
    def test_christmas_map_hook_is_not_offered_for_skin_lineup_topic(self):
        event = {"title": "Christmas Reveal Show skin roundup", "angle": "Kevin skin discussion",
                 "evidence": [{"id": value, "source_type": "official", "quote": "Christmas event"}
                              for value in (-20261210, -20261211, -20261217)]}
        self.assertTrue(christmas_skin_lineup_topic(event))
        self.assertEqual(default_hooks("identityv", event, "reward"), [])
        with self.assertRaisesRegex(ValueError, "does not match"):
            video.regenerate_from_description(
                {"title": "Snow", "hook_preset": {"pattern_id": "official-christmas-snow-words"}},
                event, self._scenes([3, 7, 7, 9, 7]), "Make shot one five seconds")

    def test_reviewer_uses_reported_blockers_when_decision_conflicts(self):
        with patch.object(video, "chat", return_value={"decision": "revise", "issues": []}):
            review = video.script_review({"scenes": self._scenes([3, 7, 7, 9, 7])},
                                         {"event": {}, "references": []})
        self.assertEqual(review, {"decision": "pass", "issues": []})

    def test_narration_repair_keeps_the_shot_plan_and_fixes_pacing(self):
        original = {"title": "Winter event", "scenes": self._scenes([3, 7, 7, 9, 7])}
        original["scenes"][1]["narration"] = (
            "Look at the snowy town today. Choose a festive activity here. "
            "Find another surprise in this place."
        )
        with patch.object(video, "chat", return_value={"scenes": [
            {"narration": "Look at the snow."},
            {"narration": "Look at the snowy town today. Choose a festive activity here."},
            {"narration": "Look at the snowy town today. Choose a festive activity here."},
            {"narration": "Look at the snowy town today. Choose a festive activity here. Find another surprise in this place."},
            {"narration": "Look at the snowy town today. Choose a festive activity here."},
        ]}):
            repaired = video.repair_narration_pacing(original, {"evidence": []}, ["Shot 2 pacing"])
        self.assertEqual([s["seconds"] for s in repaired["scenes"]], [3, 7, 7, 9, 7])
        self.assertEqual(video.narration_pacing_feedback(repaired["scenes"]), [])
        self.assertEqual(original["scenes"][1]["narration"].count("."), 3)

    def test_chinese_duration_request_and_first_shot_edit(self):
        self.assertEqual(
            video.requested_durations_from_description("第一个分镜改成5秒，第四镜改成9s"),
            {1: 5.0, 4: 9.0},
        )
        scenes = self._scenes([5, 7, 7, 9, 7])
        checked = video.checked_storyboard(
            {"title": "Winter event", "scenes": scenes}, {1}, set()
        )
        self.assertEqual(checked["scenes"][0]["seconds"], 5)

    def test_regeneration_keeps_durations_and_three_sentences_for_nine_seconds(self):
        draft = {"title": "Winter event", "scenes": self._scenes([3, 7, 7, 9, 7])}
        edited = copy.deepcopy(draft["scenes"])
        descriptions = []

        def fake_chat(prompt, context):
            descriptions.append(context["editor_description"])
            scenes = copy.deepcopy(context["requested_scenes"])
            for scene in scenes:
                scene["narration"] = "Look at the snowy town today. Choose a festive activity here. Find another surprise in this place."
                if scene["seconds"] != 9:
                    scene["narration"] = "Look at the snowy town today. Choose a festive activity here."
            return {"scenes": scenes}

        def fake_review(draft, event, scenes):
            return {**draft, "scenes": scenes, "agent_audit": []}

        with patch.object(video, "chat", side_effect=fake_chat), patch.object(
            video, "review_human_revision", side_effect=fake_review
        ):
            result = video.regenerate_from_description(
                draft, {"evidence": []}, edited,
                "Make the first shot 5 seconds; shot 4 to 9s and write three sentences.",
            )

        self.assertEqual([scene["seconds"] for scene in result["scenes"]], [5.0, 7, 7, 9.0, 7])
        self.assertEqual(video.narration_pacing_feedback(result["scenes"]), [])
        self.assertEqual(len(descriptions), 1)

    def test_changed_duration_can_regenerate_without_a_written_description(self):
        draft = {"title": "Winter event", "scenes": self._scenes([3, 7, 7, 9, 7])}
        edited = copy.deepcopy(draft["scenes"])
        edited[0]["seconds"] = 5

        def fake_chat(prompt, context):
            scenes = copy.deepcopy(context["requested_scenes"])
            for scene in scenes:
                scene["narration"] = "Look at the snowy town today. Choose a festive activity here."
                if scene["seconds"] == 9:
                    scene["narration"] += " Find another surprise in this place."
            return {"scenes": scenes}

        with patch.object(video, "chat", side_effect=fake_chat), patch.object(
            video, "review_human_revision",
            side_effect=lambda draft, event, scenes: {**draft, "scenes": scenes, "agent_audit": []},
        ):
            result = video.regenerate_from_description(draft, {"evidence": []}, edited, "")

        self.assertEqual(result["scenes"][0]["seconds"], 5)
        self.assertEqual(video.narration_pacing_feedback(result["scenes"]), [])

    @staticmethod
    def _scenes(durations):
        return [
            {"seconds": seconds, "narration": "Look at the snowy town today.",
             "subtitle": "Winter event", "visual": "Recorded gameplay", "purpose": "Show an event",
             "evidence_ids": [1], "structure_ids": []}
            for seconds in durations
        ]


if __name__ == "__main__":
    unittest.main()
