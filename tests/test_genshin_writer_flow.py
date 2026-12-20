import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import pipeline
import project_store


class GenshinWriterFlowTests(unittest.TestCase):
    def test_selecting_another_hook_archives_old_table(self):
        import promo_direction as promo
        old = dict(voiceover="Old line", on_screen_text="Old text", first_shot="Old frame")
        draft = dict(scenes=[dict(narration="Old line", subtitle="Old text", visual="Old frame")])
        state = dict(topic={"title": "Test"}, draft=draft, chosen_hook=old, rough=b"old")
        promo.archive_other_opening(state, old)
        self.assertIs(state["draft"], draft)
        promo.archive_other_opening(state, dict(old, first_shot="New frame"))
        self.assertNotIn("draft", state)
        self.assertNotIn("rough", state)
        self.assertEqual(state["draft_versions"][0]["chosen_hook"], old)

    def test_changed_brief_and_translation_keep_selected_opening(self):
        import promo_direction as promo
        hook = dict(pattern_id="creator-promo", voiceover="Where did the light go?",
                    on_screen_text="Vanishing light", first_shot="Close up on the light.",
                    brief={"footage": "old"})
        scenes = [dict(narration="光", subtitle="光", visual="Wide shot.", purpose="Reveal")
                  for i in range(6)]
        lines = [dict(narration="The light fades.", subtitle="Fade") for i in range(6)]
        with patch.object(pipeline, "chat", autospec=True, side_effect=[
                dict(title="Light", scenes=scenes), dict(lines=lines)]), patch.object(
                promo.video, "script_review", return_value=dict(decision="pass", issues=[])):
            result = promo.build({}, hook, "展示光线变化")
        first = result["scenes"][0]
        self.assertEqual((first["narration"], first["subtitle"], first["visual"]),
                         (hook["voiceover"], hook["on_screen_text"], hook["first_shot"]))
        self.assertEqual(result["scenes"][1]["subtitle"], "Fade")

    def test_player_reaction_filter(self):
        from promo_direction import reaction_hook
        self.assertTrue(reaction_hook({"first_shot": "A player's face lights up."}))
        self.assertTrue(reaction_hook({"voice_zh": "玩家都在讨论"}))
        self.assertFalse(reaction_hook({"shot": "Show the elemental reaction."}))

    def test_creator_prompt_generates_without_fixed_hook(self):
        app = AppTest.from_file("app.py", default_timeout=30)
        app.session_state["interface-language"] = "en"
        app.session_state["workflow_node"] = "writer"
        app.session_state["current_game"] = "Genshin Impact"
        app.session_state["game-switch"] = "Genshin Impact"
        app.session_state["genshin"] = {
            "topic": {"title": "Anastasya character discussion", "evidence": []},
            "chosen_hook": {"pattern_id": "character-action-showcase", "title": "Solo showcase"},
        }
        actions = ("form change", "water freezing", "bow release", "burst animation")
        scenes = [{
            "narration": f"Anastasya shows her {actions[min(i, 3)]} in the game.",
            "subtitle": "Anastasya",
            "visual": f"Record the actual in-game {actions[min(i, 3)]}.",
            "purpose": "Show requested footage",
        } for i in range(6)]
        contexts = []

        def model(prompt, context, **kwargs):
            if "independent script reviewer" in prompt:
                return {"decision": "pass", "issues": []}
            contexts.append(context)
            return {"title": "Anastasya showcase", "scenes": scenes}

        with patch.object(project_store, "save_project", return_value=True), patch.object(
            pipeline, "chat", side_effect=model
        ):
            app.run()
            self.assertNotIn("chosen_hook", app.session_state["genshin"])
            app.text_area[0].input("Show the form change, freezing water, bow and burst.").run()
            app.button(key="draft-genshin").click().run()

        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertTrue(app.session_state["genshin"].get("draft"))
        self.assertTrue(any("freezing water" in str(context) for context in contexts))
        self.assertFalse(any("shoreline" in str(context).lower() for context in contexts))


if __name__ == "__main__":
    unittest.main()
