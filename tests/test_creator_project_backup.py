import unittest

from project_store import backup_bytes, parse_backup


class CreatorProjectBackupTests(unittest.TestCase):
    def test_genshin_brief_survives_project_reload(self):
        brief = "Show the form change, freezing water, bow, and burst."
        payload = backup_bytes("genshin", {
            "creator_prompt": brief,
            "legacy_solo_removed": True,
            "draft_versions": [],
        }, "writer")
        restored, node = parse_backup(payload, "genshin")
        self.assertEqual(node, "writer")
        self.assertEqual(restored["creator_prompt"], brief)
        self.assertTrue(restored["legacy_solo_removed"])


if __name__ == "__main__":
    unittest.main()
