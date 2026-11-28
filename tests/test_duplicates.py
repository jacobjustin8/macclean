from __future__ import annotations
import os, tempfile, unittest
from macclean.model import Env
from macclean.apps import AppIndex
from macclean.scanners import duplicates
from tests.helpers import FakePlatform, make_tree

MB = 1_048_576
BIG = os.urandom(MB + 100_000)


class DuplicatesTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.env = Env(home=self.home, root="/")

    def scan(self):
        return duplicates.scan(self.env, FakePlatform(), AppIndex(), 0)

    def test_three_copies_one_group_documents_kept(self):
        make_tree(self.home, {"Downloads": {"a.bin": BIG}, "Desktop": {"b.bin": BIG},
                              "Documents": {"deep": {"c.bin": BIG}}})
        items = self.scan()
        self.assertEqual(len(items), 3)
        self.assertEqual(len({i.group for i in items}), 1)
        keepers = [i for i in items if i.keeper]
        self.assertEqual(len(keepers), 1)
        self.assertTrue(keepers[0].path.endswith("Documents/deep/c.bin"))
        self.assertTrue(all(i.category == "duplicates" for i in items))

    def test_same_head_different_tail_not_grouped(self):
        other = BIG[:-1] + bytes([BIG[-1] ^ 1])
        make_tree(self.home, {"Downloads": {"a.bin": BIG, "b.bin": other}})
        self.assertEqual(self.scan(), [])

    def test_small_files_ignored(self):
        small = b"s" * 500_000
        make_tree(self.home, {"Downloads": {"a": small, "b": small}})
        self.assertEqual(self.scan(), [])

    def test_symlink_ignored(self):
        make_tree(self.home, {"Downloads": {"a.bin": BIG}})
        make_tree(self.home, {"Desktop": {"link.bin": "->" + self.home + "/Downloads/a.bin"}})
        self.assertEqual(self.scan(), [])

    def test_inside_bundle_ignored(self):
        make_tree(self.home, {"Downloads": {"a.bin": BIG, "X.app": {"Contents": {"a.bin": BIG}}}})
        self.assertEqual(self.scan(), [])

    def test_hidden_dirs_ignored(self):
        make_tree(self.home, {"Documents": {"a.bin": BIG, ".git": {"a.bin": BIG}}})
        self.assertEqual(self.scan(), [])


if __name__ == "__main__":
    unittest.main()
