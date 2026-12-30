import copy
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
import project_store
import promo_timing


class TimingPreviewTests(unittest.TestCase):
    def test_rewrite_stays_in_writer_until_review_clicked(self):
        app = AppTest.from_file("app.py", default_timeout=30)
        for k,v in {"interface-language":"en","workflow_node":"writer","current_game":"Genshin Impact","game-switch":"Genshin Impact"}.items():
            app.session_state[k] = v
        scenes = [dict(scene=i,seconds=3,narration="Watch the water freeze.",subtitle="Ice",
                       visual="Water",evidence_ids=[]) for i in range(1,11)]
        draft = dict(scenes=scenes,title="Test",review_notes=[],warnings=[],breakdown={})
        app.session_state["genshin"] = dict(topic=dict(title="Test",evidence=[]),draft=draft)
        def adapt(original, event, rows):
            self.assertEqual(rows[1]["seconds"], 9)
            result = copy.deepcopy(original)
            result["scenes"][1].update(seconds=9,narration="Watch the water freeze. Look at the ice. See the light fade.")
            return result
        with patch.object(project_store,"save_project",return_value=True) as save, patch.object(promo_timing,"adapt",side_effect=adapt):
            app.run()
            def edit_duration(rows, **kwargs):
                rows[1]["seconds"] = 9
                return rows
            with patch("streamlit.data_editor", side_effect=edit_duration):
                next(b for b in app.button if "Save edits and adapt" in b.label).click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["workflow_node"],"writer")
            self.assertEqual(save.call_args.args[-1],"writer")
            self.assertTrue(any("3s → 9s" in x.value and "1 → 3" in x.value for x in app.markdown))
            self.assertTrue(any("3. See the light fade." in x.value for x in app.text))
            # AppTest retains stale text areas after the form revision changes.
            for field in app.text_area:
                field.input('')
            app.button(key="go-to-review").click().run()
            self.assertEqual(app.session_state["workflow_node"],"review")
            self.assertFalse(app.exception)
