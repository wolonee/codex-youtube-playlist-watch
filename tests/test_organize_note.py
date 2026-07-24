import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).parents[1] / "organize_note.py"
SPEC = importlib.util.spec_from_file_location("organize_note", MODULE_PATH)
organize_note = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(organize_note)


class OrganizeNoteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "Youtube"
        self.root.mkdir()
        self.taxonomy = Path(self.temp.name) / "taxonomy.json"
        self.state = Path(self.temp.name) / "taxonomy_state.json"
        self.taxonomy.write_text(
            json.dumps(
                {
                    "categories": ["Frontend", "Backend", "Other"],
                    "inbox": "_Inbox",
                    "incoming": "_Incoming",
                    "index": "_Index.md",
                    "promotion_threshold": 2,
                    "minimum_confidence": 0.75,
                    "maximum_category_words": 3,
                }
            )
        )

    def tearDown(self):
        self.temp.cleanup()

    def note(self, name):
        path = self.root / "_Incoming" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"# {name}\n")
        return path

    def test_existing_category(self):
        result = organize_note.place(
            self.note("one.md"), self.root, self.taxonomy, self.state, "Frontend", 0.9
        )
        self.assertEqual("Frontend", result["category"])
        self.assertTrue(Path(result["note_path"]).is_file())

    def test_unknown_topic_starts_in_inbox_then_promotes(self):
        first = organize_note.place(
            self.note("one.md"), self.root, self.taxonomy, self.state, "Machine Learning", 0.9
        )
        self.assertEqual("_Inbox", first["category"])
        second = organize_note.place(
            self.note("two.md"), self.root, self.taxonomy, self.state, "Machine Learning", 0.9
        )
        self.assertTrue(second["promoted"])
        self.assertEqual(2, len(list((self.root / "Machine Learning").glob("*.md"))))

    def test_low_confidence_stays_in_inbox(self):
        result = organize_note.place(
            self.note("one.md"), self.root, self.taxonomy, self.state, "New Topic", 0.4
        )
        self.assertEqual("_Inbox", result["category"])

    def test_index_groups_notes(self):
        organize_note.place(
            self.note("one.md"), self.root, self.taxonomy, self.state, "Frontend", 0.9
        )
        index = (self.root / "_Index.md").read_text()
        self.assertIn("## Frontend", index)
        self.assertIn("[[Frontend/one|one]]", index)


if __name__ == "__main__":
    unittest.main()
