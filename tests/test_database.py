import os
import tempfile
import time
import unittest
from pathlib import Path

from database import Database


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "history.db"
        self.db = Database(self.path)
        self.addCleanup(self.db.close)

    def test_add_and_count(self):
        item, is_new = self.db.add_item("text", "hello world")
        self.assertTrue(is_new)
        self.assertEqual(item.content, "hello world")
        self.assertEqual(self.db.count(), 1)
        self.assertEqual(self.db.get(item.id).content, "hello world")

    def test_dedupe_moves_to_top(self):
        first, _ = self.db.add_item("text", "alpha", created_at=1000.0)
        second, _ = self.db.add_item("text", "beta", created_at=2000.0)
        self.assertEqual([i.id for i in self.db.list_items()], [second.id, first.id])
        again, is_new = self.db.add_item("text", "alpha", created_at=3000.0)
        self.assertFalse(is_new)
        self.assertEqual(again.id, first.id)
        self.assertEqual(self.db.count(), 2)
        items = self.db.list_items()
        self.assertEqual(items[0].id, first.id)
        self.assertAlmostEqual(items[0].created_at, 3000.0)

    def test_pinned_sorting_and_trim(self):
        ids = []
        for i in range(5):
            item, _ = self.db.add_item("text", f"item {i}", created_at=1000.0 + i)
            ids.append(item.id)
        self.db.set_pinned(ids[0], True)
        self.assertEqual(self.db.list_items()[0].id, ids[0])
        removed = self.db.trim(3)
        self.assertEqual(removed, 2)
        self.assertEqual(self.db.count(), 3)
        remaining = {i.id for i in self.db.list_items()}
        self.assertIn(ids[0], remaining)  # pinned survives
        self.assertIn(ids[3], remaining)

    def test_delete_and_clear(self):
        a, _ = self.db.add_item("text", "a")
        b, _ = self.db.add_item("text", "b")
        self.db.set_pinned(b.id, True)
        self.db.delete(a.id)
        self.assertEqual(self.db.count(), 1)
        self.db.clear_all(keep_pinned=True)
        self.assertEqual(self.db.count(), 1)
        self.db.clear_all()
        self.assertEqual(self.db.count(), 0)

    def test_purge_older_than(self):
        old, _ = self.db.add_item("text", "old", created_at=time.time() - 10 * 86400)
        new, _ = self.db.add_item("text", "new", created_at=time.time())
        pinned, _ = self.db.add_item("text", "pinned", created_at=time.time() - 10 * 86400)
        self.db.set_pinned(pinned.id, True)
        removed = self.db.purge_older_than(7)
        self.assertEqual(removed, 1)
        ids = {i.id for i in self.db.list_items()}
        self.assertNotIn(old.id, ids)
        self.assertIn(new.id, ids)
        self.assertIn(pinned.id, ids)
        self.assertEqual(self.db.purge_older_than(0), 0)

    def test_search_and_category_filter(self):
        self.db.add_item("text", "LiderClip clipboard manager")
        self.db.add_item("link", "https://github.com/liderclip")
        self.db.add_item("code", "def liderclip_main():\n    pass")
        self.assertEqual(len(self.db.search("liderclip")), 3)
        self.assertEqual(len(self.db.search("liderclip", kind="link")), 1)
        self.assertEqual(len(self.db.search("git")), 1)  # prefix match
        self.assertEqual(len(self.db.search("clip")), 1)  # token prefix match
        self.assertEqual(len(self.db.search("does-not-exist")), 0)
        self.assertEqual(self.db.count_results("liderclip"), 3)
        self.assertEqual(self.db.count_results("liderclip", kind="code"), 1)
        self.assertEqual(self.db.count(kind="link"), 1)
        # Special characters must not break the query.
        self.assertEqual(self.db.search('"quoted" OR (bad) *'), [])
        self.assertEqual(len(self.db.search("github.com/liderclip")), 1)

    def test_pagination(self):
        for i in range(60):
            self.db.add_item("text", f"entry number {i}", created_at=1000.0 + i)
        first = self.db.list_items(limit=25, offset=0)
        second = self.db.list_items(limit=25, offset=25)
        third = self.db.list_items(limit=25, offset=50)
        self.assertEqual((len(first), len(second), len(third)), (25, 25, 10))
        seen = {i.id for i in first + second + third}
        self.assertEqual(len(seen), 60)
        self.assertEqual(first[0].content, "entry number 59")

    def test_image_items(self):
        img = Path(self.tmp.name) / "img.png"
        img.write_bytes(b"\x89PNG fake")
        item, _ = self.db.add_item("image", "", image_path=str(img), size=9)
        self.assertEqual(self.db.count(kind="image"), 1)
        self.assertIn(str(img), self.db.image_paths())
        self.assertEqual(item.preview, "Image")
        # Same image again dedupes.
        _, is_new = self.db.add_item("image", "", image_path=str(img), size=9)
        self.assertFalse(is_new)

    def test_corruption_recovery(self):
        self.db.close()
        self.path.write_bytes(b"this is not a sqlite database at all" * 100)
        db = Database(self.path)
        self.addCleanup(db.close)
        self.assertEqual(db.count(), 0)
        backups = list(Path(self.tmp.name).glob("history.db.corrupt-*"))
        self.assertTrue(backups, "corrupted database should be kept as a backup")
        item, _ = db.add_item("text", "after recovery")
        self.assertEqual(db.get(item.id).content, "after recovery")

    def test_persistence_across_reopen(self):
        self.db.add_item("text", "persisted")
        self.db.close()
        db = Database(self.path)
        self.addCleanup(db.close)
        self.assertEqual(db.count(), 1)
        self.assertEqual(db.search("persist")[0].content, "persisted")


if __name__ == "__main__":
    unittest.main()
