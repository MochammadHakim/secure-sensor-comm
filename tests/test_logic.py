import random
import unittest

from common import logic


class Fixed:
    """Stand-in for random.Random with a fixed uniform() result."""

    def __init__(self, value):
        self.value = value

    def uniform(self, a, b):
        return self.value


class TemperatureTest(unittest.TestCase):
    def test_m01_formula(self):
        self.assertEqual(logic.temp_m01(Fixed(-1)), 35)
        self.assertEqual(logic.temp_m01(Fixed(0)), 40)
        self.assertEqual(logic.temp_m01(Fixed(1)), 45)

    def test_m01_stays_in_range(self):
        rng = random.Random(1)
        for _ in range(1000):
            self.assertTrue(35 <= logic.temp_m01(rng) <= 45)

    def test_m02_formula(self):
        self.assertEqual(logic.temp_m02(0.5, 0), 5)
        self.assertEqual(logic.temp_m02(0.5, 128), 69)

    def test_adc_is_integer_in_range(self):
        rng = random.Random(2)
        values = {logic.random_adc(rng) for _ in range(5000)}
        self.assertTrue(all(isinstance(v, int) and 0 <= v <= 128 for v in values))
        self.assertIn(0, values)
        self.assertIn(128, values)


class CommandTest(unittest.TestCase):
    def test_each_command(self):
        self.assertAlmostEqual(logic.apply_command(0.5, "INC01"), 0.6)
        self.assertAlmostEqual(logic.apply_command(0.5, "INC02"), 0.7)
        self.assertAlmostEqual(logic.apply_command(0.5, "DEC01"), 0.4)
        self.assertAlmostEqual(logic.apply_command(0.5, "DEC02"), 0.3)

    def test_unknown_command(self):
        for bad in ("inc01", "INC03", "", None, 5):
            self.assertIsNone(logic.apply_command(0.5, bad))

    def test_no_float_drift(self):
        k = logic.K_DEFAULT
        for _ in range(10):
            k = logic.apply_command(k, "INC01")
        self.assertEqual(k, 1.5)


class CombineTest(unittest.TestCase):
    def test_close_readings_are_averaged(self):
        td, tf, error = logic.combine(40, 38)
        self.assertEqual((td, tf, error), (2, 39, False))

    def test_just_below_limit_is_ok(self):
        self.assertFalse(logic.combine(40, 35.01)[2])
        self.assertFalse(logic.combine(35.01, 40)[2])

    def test_limit_and_beyond_is_error(self):
        for t1, t2 in ((40, 35), (35, 40), (40, 30), (30, 40)):
            _, tf, error = logic.combine(t1, t2)
            self.assertTrue(error)
            self.assertEqual(tf, 0)


if __name__ == "__main__":
    unittest.main()
