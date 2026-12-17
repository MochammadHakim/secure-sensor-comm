import json
import unittest

from common.message import now_us, sized_json


class SizedJsonTest(unittest.TestCase):
    def test_exact_length_for_assignment_sizes(self):
        for n in (1, 99999, 10 ** 9):
            for size in (50, 100, 150, 200, 250):
                raw = sized_json({"s": "M01", "n": n}, size)
                self.assertEqual(len(raw), size)
                self.assertEqual(json.loads(raw)["n"], n)

    def test_too_small_raises(self):
        with self.assertRaises(ValueError):
            sized_json({"s": "M01", "n": 1}, 10)

    def test_clock_is_microseconds(self):
        self.assertGreater(now_us(), 1_600_000_000_000_000)


if __name__ == "__main__":
    unittest.main()
