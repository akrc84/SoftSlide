"""The Daily board must never change for a given date. Run: python -m unittest discover tests"""
import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import daily  # noqa: E402

# Boards the game has shown on these dates. If this test fails, the Daily algorithm changed:
# revert it, because players on different versions would get different boards.
KNOWN = {
    datetime.date(2026, 12, 1): [2, 13, 15, 10, 14, 8, 5, 4, 6, 1, 0, 7, 9, 12, 3, 11],
    datetime.date(2026, 12, 31): [4, 5, 1, 11, 12, 0, 7, 15, 13, 10, 2, 8, 3, 6, 9, 14],
    datetime.date(2027, 1, 1): [0, 4, 6, 13, 15, 7, 3, 14, 1, 9, 10, 8, 11, 12, 5, 2],
    datetime.date(2028, 2, 29): [0, 8, 6, 14, 5, 4, 13, 1, 15, 2, 7, 3, 9, 12, 11, 10],
}


class DailyBoardTest(unittest.TestCase):
    def test_known_boards(self):
        for date, expected in KNOWN.items():
            self.assertEqual(daily.board(date), expected, date)

    def test_valid_and_unsolved(self):
        for k in range(60):
            b = daily.board(datetime.date(2026, 12, 1) + datetime.timedelta(days=k))
            self.assertEqual(sorted(b), list(range(16)))
            self.assertNotEqual(b, list(range(1, 16)) + [0])

    def test_number(self):
        self.assertEqual(daily.number(datetime.date(2026, 12, 1)), 1)
        self.assertEqual(daily.number(datetime.date(2027, 1, 1)), 32)


if __name__ == "__main__":
    unittest.main()
