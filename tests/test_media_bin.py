import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
import media_bin
import project_store
from asset_library import windows


class MediaBinTests(unittest.TestCase):
    def test_remove_one_source_and_restore(self):
        items = [dict(title="Lake", digest=char * 64, duration=14) for char in "ab"]
        names = list(windows(items))
        rows = [dict(scene=i, asset=name, start=5) for i, name in enumerate(names, 1)]
        state = dict(draft=dict(scenes=rows), before=rows, revision=1, rough=b"old",
                     visual_matches=(rows, [{"Asset": name} for name in names]))
        changed = media_bin.change_media(state, items[0], rows)
        self.assertTrue(all(not r["asset"] for r in changed["before"][:3]))
        self.assertEqual(changed["before"][3:], rows[3:])
        self.assertEqual(changed["visual_matches"][1][0]["Asset"], "")
        self.assertNotIn("rough", changed)
        self.assertEqual(media_bin.split_media(items, state), (items, []))
        data, _ = project_store.parse_backup(project_store.backup_bytes("genshin", changed, "video"), "genshin")
        self.assertEqual(media_bin.split_media(items, data), (items[1:], items[:1]))
        restored = media_bin.change_media(data, items[0], rows, True)
        self.assertEqual(media_bin.split_media(items, restored), (items, []))

    def test_delete_requires_confirmation_and_can_restore(self):
        with tempfile.TemporaryDirectory() as root, patch.object(project_store.p, "DATA", Path(root)):
            app = AppTest.from_string("""
import streamlit as st
import media_bin
state = st.session_state.setdefault("test", {"draft":{"scenes":[]}})
items = [dict(title="Demo", duration=12, digest="a"*64)]
active, trash = media_bin.split_media(items, state)
media_bin.panel("genshin", "x"*32, state, active, trash, [])
""").run()
            app.selectbox[0].select("a"*64).run()
            self.assertTrue(app.button[0].disabled)
            app.checkbox[0].check().run()
            app.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertIn("Demo", app.button[0].label)
            self.assertEqual(app.session_state["test"]["removed_media"], ["a"*64])
            app.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["test"]["removed_media"], [])
