"""Every local link in the Markdown files must lead to a file that exists."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md"), *(ROOT / "examples").glob("*.md")]


class Links(unittest.TestCase):
    def test_local_links(self):
        checked = 0
        for doc in FILES:
            for link in re.findall(r"\]\(([^)\s]+)\)", doc.read_text(encoding="utf-8")):
                if re.match(r"[a-z]+:|#", link):
                    continue
                checked += 1
                with self.subTest(file=doc.name, link=link):
                    self.assertTrue((doc.parent / link.split("#")[0]).exists())
        self.assertGreater(checked, 0)


if __name__ == "__main__":
    unittest.main()
