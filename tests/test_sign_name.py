import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import sign_name as sn

TEMPLATE = "BEFORE\n<!-- SIGNED_START -->\n\n<!-- SIGNED_END -->\nAFTER"


class TestSignName(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.readme_path = os.path.join(self.test_dir, "README.md")

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def write(self, content):
        with open(self.readme_path, "w", encoding="utf-8") as f:
            f.write(content)

    def read(self):
        with open(self.readme_path, "r", encoding="utf-8") as f:
            return f.read()

    def test_sanitize_username(self):
        self.assertEqual(sn.sanitize_username("octocat"), "octocat")
        self.assertEqual(sn.sanitize_username("@octocat"), "octocat")
        self.assertEqual(sn.sanitize_username("user-123"), "user-123")
        with self.assertRaises(ValueError):
            sn.sanitize_username("invalid;rm -rf /")
        with self.assertRaises(ValueError):
            sn.sanitize_username("has spaces")

    def test_first_signature(self):
        self.write(TEMPLATE)
        sn.update_readme(self.readme_path, "Alice")
        updated = self.read()
        self.assertIn("[@Alice](https://github.com/Alice)", updated)
        self.assertTrue(updated.startswith("BEFORE\n<!-- SIGNED_START -->\n"))
        self.assertTrue(updated.endswith("\n<!-- SIGNED_END -->\nAFTER"))

    def test_newest_first_and_dedupe(self):
        self.write(TEMPLATE)
        sn.update_readme(self.readme_path, "Alice")
        sn.update_readme(self.readme_path, "Bob")
        sn.update_readme(self.readme_path, "alice")
        updated = self.read()
        self.assertEqual(updated.count("https://github.com/"), 2)
        self.assertLess(updated.index("@alice"), updated.index("@Bob"))

    def test_cap(self):
        self.write(TEMPLATE)
        for i in range(sn.MAX_NAMES + 5):
            sn.update_readme(self.readme_path, f"user{i}")
        self.assertEqual(self.read().count("https://github.com/"), sn.MAX_NAMES)

    def test_fail_closed_missing_markers(self):
        content = "NO MARKERS HERE"
        self.write(content)
        with self.assertRaises(ValueError):
            sn.update_readme(self.readme_path, "Alice")
        self.assertEqual(self.read(), content)


if __name__ == "__main__":
    unittest.main()
