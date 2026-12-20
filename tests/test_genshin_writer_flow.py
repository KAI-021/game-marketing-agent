import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import pipeline
import project_store


class GenshinWriterFlowTests(unittest.TestCase):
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
