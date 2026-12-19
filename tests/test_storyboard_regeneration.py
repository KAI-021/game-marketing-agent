import copy
import unittest
from unittest.mock import patch

import video


class StoryboardRegenerationTests(unittest.TestCase):
    def test_selected_snow_hook_sets_the_editorial_focus(self):
        event = {"title": "Christmas Reveal Show skin roundup", "angle": "Kevin skin discussion",
                 "evidence": [{"id": value, "source_type": "official", "quote": "Christmas event"}
                              for value in (-20261210, -20261211, -20261217)]}
        focused = video.event_for_selected_hook(
            event, {"pattern_id": "official-christmas-snow-words", "evidence_ids": [-20261217]})
        self.assertEqual(focused["title"], "Words in the Christmas snow")
        self.assertEqual(event["title"], "Christmas Reveal Show skin roundup")

    def test_reviewer_uses_reported_blockers_when_decision_conflicts(self):
        with patch.object(video, "chat", return_value={"decision": "revise", "issues": []}):
            review = video.script_review({"scenes": self._scenes([3, 7, 7, 9, 7])},
                                         {"event": {}, "references": []})
        self.assertEqual(review, {"decision": "pass", "issues": []})

    def test_editor_selected_long_shot_style_is_advice(self):
        issue = {"scene": 4, "severity": "blocker", "reason": "The 20-second shot is a procedural news-bulletin walkthrough.",
                 "fix": "Vary the beats."}
        with patch.object(video, "chat", return_value={"decision": "revise", "issues": [issue]}):
            review = video.script_review({"scenes": self._scenes([5, 5, 7, 20, 7])},
                                         {"event": {}, "references": []})
        self.assertEqual(review["decision"], "pass")
        self.assertEqual(review["issues"][0]["severity"], "advice")

    def test_unsupported_outcome_is_retried_for_any_topic(self):
        draft = {"title": "Event", "scenes": self._scenes([5, 7, 7, 9, 7])}
        event = {"evidence": [{"id": 1, "quote": "A new activity is available", "url": "https://example.com",
                               "source_type": "official"}]}
        attempts = []

        def fake_chat(prompt, context):
            self.assertIn("For every topic", prompt)
            attempts.append(context["previous_feedback"])
            scenes = copy.deepcopy(context["requested_scenes"])
            for scene in scenes:
                count = round(scene["seconds"] / 3)
                scene["narration"] = "Explore the new event activity today. " * count
            scenes[-1]["visual"] = "Show the documented activity."
            if not context["previous_feedback"]:
                scenes[-1]["visual"] = "Hold the invented result."
            return {"scenes": scenes}

        def fake_review(draft, event, scenes):
            if "invented result" in scenes[-1]["visual"]:
                raise ValueError("Shot 5: An on-screen result is not established by the cited evidence")
            return {**draft, "scenes": scenes, "agent_audit": []}

        with patch.object(video, "chat", side_effect=fake_chat), patch.object(
            video, "review_human_revision", side_effect=fake_review,
        ):
            result = video.regenerate_from_description(draft, event, draft["scenes"], "Keep the durations.")
        self.assertEqual([row["seconds"] for row in result["scenes"]], [5, 7, 7, 9, 7])
        self.assertEqual(len(attempts), 2)
        self.assertIn("not established", attempts[1][0])

    def test_narration_repair_keeps_the_shot_plan_and_fixes_pacing(self):
        original = {"title": "Winter event", "scenes": self._scenes([3, 7, 7, 9, 7])}
        for index, scene in enumerate(original["scenes"], start=1):
            scene["scene"] = index
            scene["narration"] = ("Look at the snowy town today. Choose a festive activity here."
                                  if scene["seconds"] == 7 else
                                  "Look at the snowy town today. Choose a festive activity here. Find another surprise in this place."
                                  if scene["seconds"] == 9 else "Look at the snow.")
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
                draft, {"evidence": [{"id": 1, "quote": "Christmas event", "url": "https://example.com"}]}, edited,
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
            result = video.regenerate_from_description(
                draft, {"evidence": [{"id": 1, "quote": "Christmas event", "url": "https://example.com"}]}, edited, "")

        self.assertEqual(result["scenes"][0]["seconds"], 5)
        self.assertEqual(video.narration_pacing_feedback(result["scenes"]), [])

    def test_description_regeneration_repairs_fast_first_shot(self):
        draft = {"title": "Snow", "scenes": self._scenes([3, 7, 7, 9, 7]),
                 "hook_preset": {"pattern_id": "official-christmas-snow-words",
                                 "voiceover": "What does the snow say?", "evidence_ids": [1]}}
        event = {"title": "Christmas event", "evidence": [
            {"id": 1, "quote": "Words in the snow", "url": "https://example.com", "source_type": "official"}]}
        calls = []

        def fake_chat(prompt, context):
            calls.append(context)
            if "requested_scenes" in context:
                scenes = copy.deepcopy(context["requested_scenes"])
                scenes[0]["narration"] = "What does the snow say? Look closely at this wonderful Christmas feature waiting in the festive public map today."
                for scene in scenes[1:]:
                    scene["narration"] = "Look at the snowy town today. Choose a festive activity here."
                    if scene["seconds"] == 9:
                        scene["narration"] += " Find another surprise in this place."
                return {"scenes": scenes}
            return {"scenes": [
                {"narration": "What does the snow say? Look right here."},
                *[{"narration": "Look at the snowy town today. Choose a festive activity here."}
                  for _ in range(2)],
                {"narration": "Look at the snowy town today. Choose a festive activity here. Find another surprise in this place."},
                {"narration": "Look at the snowy town today. Choose a festive activity here."},
            ]}

        edited = copy.deepcopy(draft["scenes"])
        edited[0]["seconds"] = 5
        with patch.object(video, "chat", side_effect=fake_chat), patch.object(
            video, "review_human_revision",
            side_effect=lambda draft, event, scenes: {**draft, "scenes": scenes, "agent_audit": []},
        ):
            result = video.regenerate_from_description(draft, event, edited, "")
        self.assertEqual(result["scenes"][0]["seconds"], 5)
        self.assertEqual(result["scenes"][0]["narration"], "What does the snow say? Look right here.")
        self.assertEqual(len(calls), 2)

    def test_pacing_repair_retries_only_failing_shots(self):
        draft = {"title": "Event", "scenes": self._scenes([5, 7, 7, 9, 7])}
        event = {"evidence": [{"id": 1, "quote": "Event activity", "url": "https://example.com"}]}
        repair_calls = []

        def fake_chat(prompt, context):
            if "requested_scenes" in context:
                scenes = copy.deepcopy(context["requested_scenes"])
                for scene in scenes:
                    scene["narration"] = "See the new event activity today. Explore everything it offers now."
                    if scene["seconds"] == 9:
                        scene["narration"] += " Try it in the game."
                scenes[2]["narration"] = "See the new event activity today. Explore everything it offers now. Try it in the game."
                return {"scenes": scenes}
            repair_calls.append(context["issues"])
            lines = [{"narration": "This unrelated replacement should be ignored."}
                     for _ in context["scenes"]]
            lines[2]["narration"] = ("See the new event activity today. Explore everything it offers now. Try it in the game."
                                      if len(repair_calls) == 1 else
                                      "See the new event activity today. Explore everything it offers now.")
            return {"scenes": lines}

        with patch.object(video, "chat", side_effect=fake_chat), patch.object(
            video, "review_human_revision",
            side_effect=lambda draft, event, scenes: {**draft, "scenes": scenes, "agent_audit": []},
        ):
            result = video.regenerate_from_description(draft, event, draft["scenes"], "Keep the durations.")
        self.assertEqual(len(repair_calls), 2)
        self.assertEqual(result["scenes"][2]["narration"], "See the new event activity today. Explore everything it offers now.")
        self.assertEqual(result["scenes"][1]["narration"], "See the new event activity today. Explore everything it offers now.")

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
