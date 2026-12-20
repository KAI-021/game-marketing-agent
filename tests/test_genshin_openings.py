import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import promo_direction
import official_genshin


class GenshinOpeningsTests(unittest.TestCase):

    def test_forms_retry_only_missing_question(self):
        def hook(form, screen, voice):
            return dict(form=form, screen=screen, voice=voice, style=form, shot="Lake freezes",
                        style_zh="类型", screen_zh="标题", voice_zh="配音", shot_zh="湖面结冰")
        with patch.object(promo_direction.pipeline, "chat", side_effect=[
            {"hooks": [hook("mystery", "Her path turns to ice?", "She walks."),
                       hook("contrast", "Who needs a bridge?", "Anastasya just walks."),
                       hook("detail", "Watch her feet.", "Follow the frost."),
                       hook("impact", "The entire lake!", "How did she do that?"),
                       hook("challenge", "Would you step out?", "Which path would you take?")]},
            {"hooks": [hook("mystery", "How does she cross?", "How does she get across the lake?")]},
            {"reviews": [{"index": i, "supported": True} for i in range(5)]}
        ]) as chat:
            rows = promo_direction.openings({"game": "genshin", "footage": "Lake freezes"}, [])
        self.assertEqual(list(chat.call_args_list[1].args[1]["requested_forms"]), ["mystery"])
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r["screen"].endswith("?") for r in rows[:3]))
        self.assertIn("How does she cross?", [r["screen"] for r in rows])

    def test_older_project_with_null_creator_prompt_opens_hooks(self):
        app = AppTest.from_file("app.py", default_timeout=30)
        app.session_state["interface-language"] = "zh"
        app.session_state["workflow_node"] = "hooks"
        app.session_state["current_game"] = "Genshin Impact"
        app.session_state["game-switch"] = "Genshin Impact"
        app.session_state["genshin"] = {
            "topic": {"title": "Anastasya discussion", "title_zh": "安娜丝塔夏角色讨论",
                      "editorial_lane": "story", "evidence": []},
            "creator_prompt": None,
        }
        app.run()
        self.assertFalse(app.exception)
        self.assertTrue(any(button.key.endswith("generate") for button in app.button))

    def test_official_source_excludes_player_posts_and_empty_articles(self):
        def data(name, params):
            if name == "getNewsList":
                if params["type"] == 1:
                    return {"list": []}
                return {"list": [
                    {"post": {"post_id": 1, "subject": "Anastasya character trailer"},
                     "user": {"uid": "1015537"}},
                    {"post": {"post_id": 2, "subject": "Anastasya fan theory"},
                     "user": {"uid": "999"}},
                    {"post": {"post_id": 3, "subject": "Anastasya infographic"},
                     "user": {"uid": "1015537"}},
                ]}
            return {"post": {"user": {"uid": "1015537"},
                             "post": {"content": "<p>Official character trailer: Anastasya appears in this newly published in-game video.</p>"
                                      if params["post_id"] == 1 else "<p>Image only</p>"}}}

        with patch.object(official_genshin, "_get", side_effect=data):
            rows = official_genshin.character_sources({"title": "Anastasya character discussion"})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["url"], "https://www.hoyolab.com/article/1")

    def test_rejected_generic_hook_is_not_recommended(self):
        def hook(screen, voice):
            return dict(style=screen, screen=screen, voice=voice,
                        shot="In-game shot of the requested form change.",
                        style_zh="角色开场", screen_zh="角色开场",
                        voice_zh="角色开场", shot_zh="展示游戏内形态切换。")

        with patch.object(promo_direction.pipeline, "chat", side_effect=[
            {"hooks": [hook("Meet Anastasya", "Watch her change form."),
                       hook("A mystery awaits", "Look closer.")]},
            {"hooks": []},
            {"reviews": [{"index": 0, "supported": True, "reason": "Specific action"},
                         {"index": 1, "supported": False, "reason": "Generic"}]},
        ]):
            rows = promo_direction.openings(
                {"subject_en": "Anastasya", "footage": "Form change in-game"}, [])
        self.assertEqual([row["screen"] for row in rows], ["Meet Anastasya"])

    def test_genshin_hook_page_uses_creator_brief(self):
        app = AppTest.from_file("app.py", default_timeout=30)
        app.session_state["interface-language"] = "en"
        app.session_state["workflow_node"] = "hooks"
        app.session_state["current_game"] = "Genshin Impact"
        app.session_state["game-switch"] = "Genshin Impact"
        app.session_state["genshin"] = {
            "topic": {"title": "Anastasya discussion", "title_zh": "安娜丝塔夏角色讨论",
                      "editorial_lane": "story", "evidence": []},
        }
        app.run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Creative prompt" in item.label for item in app.text_area))
        self.assertFalse(any(button.key == "generate-hooks-genshin" for button in app.button))
        self.assertTrue(any(button.key.endswith("generate") and not button.disabled
                            for button in app.button))

    def test_story_topic_generates_from_official_source_without_footage(self):
        app = AppTest.from_file("app.py", default_timeout=30)
        app.session_state["interface-language"] = "en"
        app.session_state["workflow_node"] = "hooks"
        app.session_state["current_game"] = "Genshin Impact"
        app.session_state["game-switch"] = "Genshin Impact"
        app.session_state["genshin"] = {
            "topic": {"title": "Anastasya discussion", "title_zh": "安娜丝塔夏角色讨论",
                      "editorial_lane": "story", "evidence": []},
        }
        proposal = dict(form="mystery", style="Official action", screen="What weapon does Anastasya wield?",
                        voice="What does Anastasya aim with?",
                        shot="Proposed in-game capture: Anastasya draws her bow.",
                        style_zh="官方动作", screen_zh="安娜丝塔夏用什么武器？",
                        voice_zh="安娜丝塔夏用什么瞄准？", shot_zh="计划录制游戏内拉弓。",
                        source_urls=["https://www.hoyolab.com/article/1"])
        source = dict(title="Official skill showcase", url=proposal["source_urls"][0],
                      excerpt="Anastasya uses a bow in her official skill showcase.")
        with patch.object(official_genshin, "character_sources", return_value=[source]), \
             patch.object(promo_direction.pipeline, "chat", side_effect=[
                 {"hooks": [proposal]}, {"hooks": []},
                 {"reviews": [{"index": 0, "supported": True, "reason": "Official action"}]},
             ]):
            app.run()
            next(button for button in app.button if button.key.endswith("generate")).click()
            app.run()
        self.assertFalse(app.exception)
        self.assertTrue(any("What weapon does Anastasya wield?" in item.value for item in app.subheader))
        self.assertFalse(any(button.key == "generate-hooks-genshin" for button in app.button))


if __name__ == "__main__":
    unittest.main()
