import unittest

from app.money import format_cents, parse_amount, settle, split


class MoneyTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_amount("12,50"), 1250)

    def test_rejects_bad_amounts(self):
        for bad in ("", "abc", "-1", "0", "1.005", "NaN", "1e999999"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_amount(bad)

    def test_format_negative(self):
        self.assertEqual(format_cents(-5), "-0.05")

    def test_split_keeps_every_cent(self):
        self.assertEqual(split(100, [1, 2, 3]), {1: 34, 2: 33, 3: 33})

    def test_settle(self):
        self.assertEqual(settle({1: 500, 2: -200, 3: -300}),
                         [(3, 1, 300), (2, 1, 200)])
