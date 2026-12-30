"""Run: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from verify import contains, norm  # noqa: E402


class Quotes(unittest.TestCase):
    def found(self, text, quote):
        return contains(norm(text), norm(quote))

    def test_real_quotes(self):
        for text, quote in [
            ("Senior  Developer,\n2019–2021 at Acme, Kraków", "senior developer 2019-2021 at Acme."),
            ("Używam .NET, C# i C++ codziennie", ".NET, C# i C++"),
            ("mam 2,5 roku w Javie", "2,5 roku w Javie"),
        ]:
            self.assertTrue(self.found(text, quote), quote)

    def test_near_misses(self):
        for text, quote in [
            ("1.5 years of Angular", "5 years of Angular"),
            ("about 2,5 years of Java", "5 years of Java"),
            ("non-commercial experience in Angular", "commercial experience in Angular"),
            ("I know JavaScript very well", "I know Java"),
            ("experience in modern C++ code", "experience in modern C"),
        ]:
            self.assertFalse(self.found(text, quote), quote)


if __name__ == "__main__":
    unittest.main()
