"""Offline host-index unit checks. Uses invented examples only."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from intent import build_index, lookup, normalize


def ask(rows, text, mode="phrase"):
    return lookup(build_index(rows, mode), normalize(text, mode), mode)


class IndexTests(unittest.TestCase):
    def setUp(self):
        self.a = [(f"my card is missing {i}", "lost_card") for i in range(15)]
        self.b = [(f"get me a replacement {i}", "replacement") for i in range(15)]

    def test_exact(self):
        pairs = [("hello!", "greeting")]
        self.assertEqual(ask(pairs, "hello!", "exact")["label"], "greeting")
        self.assertFalse(ask(pairs, "Hello!", "exact")["reviewed"])
        self.assertEqual(ask(pairs, "Hello!", "fold")["label"], "greeting")
        self.assertEqual(normalize("  HELLO ! . ? ", "fold"), "hello")
        self.assertTrue(ask(pairs+[("hello!", "farewell")], "hello!", "exact")["conflict"])

    def test_count_examples_once(self):
        self.assertFalse(ask(self.a[:14]*3, "my card is missing")["reviewed"])
        repeated = [("my card is missing " * 16, "lost_card")]
        self.assertFalse(ask(repeated, "my card is missing")["reviewed"])
        self.assertEqual(ask(self.a, "Oh, MY card is missing!")["label"], "lost_card")
        self.assertFalse(ask(self.a, "my card is missing2")["reviewed"])

    def test_conflicts(self):
        self.assertTrue(ask(self.a+self.b, "My card is missing. Get me a replacement!")["conflict"])
        for label in ("oos", "unclear"):
            self.assertFalse(ask(self.a+[("my card is missing", label)], "my card is missing")["reviewed"])
        self.assertFalse(ask([("oof", "oos")], "oof", "exact")["reviewed"])

    def test_bad_data(self):
        for bad in (None, [("bad", "")], [("a"*4097, "b")], [("a", "é"*129)], [([], "x")]):
            with self.assertRaises(ValueError):
                build_index(bad, "exact")
        with self.assertRaises(ValueError):
            build_index([], "unknown")
        with self.assertRaises(ValueError):
            lookup(build_index([], "fold"), "x", "exact")


if __name__ == "__main__":
    unittest.main()
