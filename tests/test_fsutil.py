from __future__ import annotations
import os, tempfile, unittest
from macclean import fsutil
from tests.helpers import make_tree


class FsutilTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_dir_size_sums_files(self):
        make_tree(self.tmp + "/d", {"a": b"x" * 10, "sub": {"b": b"y" * 5}})
        self.assertEqual(fsutil.dir_size(self.tmp + "/d"), 15)

    def test_dir_size_does_not_follow_symlinks(self):
        make_tree(self.tmp, {"big": b"z" * 1000})
        make_tree(self.tmp + "/d", {"a": b"x" * 10, "link": "->" + self.tmp + "/big"})
        size = fsutil.dir_size(self.tmp + "/d")
        self.assertLess(size, 1000)
        self.assertGreaterEqual(size, 10)

    def test_dir_size_of_file(self):
        make_tree(self.tmp, {"f": b"x" * 7})
        self.assertEqual(fsutil.dir_size(self.tmp + "/f"), 7)

    def test_safe_listdir_missing(self):
        self.assertEqual(fsutil.safe_listdir(self.tmp + "/nope"), [])

    def test_is_dataless(self):
        class St: st_flags = 0x40000000
        self.assertTrue(fsutil.is_dataless(St()))
        class St2: pass
        self.assertFalse(fsutil.is_dataless(St2()))


if __name__ == "__main__":
    unittest.main()
