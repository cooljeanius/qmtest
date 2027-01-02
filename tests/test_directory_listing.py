import os
import unittest
from distutils.core import Distribution

from qm.dist.command.build_extensions import build_extensions


class DirectoryListingTests(unittest.TestCase):
    def test_build_extension_files_are_sorted(self):
        command = build_extensions(Distribution())
        command.extensions = "extensions"
        original_listdir = os.listdir
        try:
            # dircache returned sorted entries regardless of filesystem order.
            os.listdir = lambda path: ["z.py", "other.txt", "a.py",
                                       "classes.qmc"]
            self.assertEqual(command.get_input(), [
                os.path.join("extensions", "a.py"),
                os.path.join("extensions", "classes.qmc"),
                os.path.join("extensions", "z.py"),
            ])
        finally:
            os.listdir = original_listdir


if __name__ == "__main__":
    unittest.main()
