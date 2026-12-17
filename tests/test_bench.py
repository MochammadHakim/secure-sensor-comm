import unittest

from benchmark.bench_compute import HEADER, SIZES, measure, percentile
from benchmark.report import summarize
from common.crypto.envelope import Envelope

SECRET = bytes(range(32))


class MeasureTest(unittest.TestCase):
    def test_row_matches_header_for_every_cipher_and_key(self):
        env = Envelope(SECRET)
        for cipher in ("aes", "speck"):
            for key_bits in (128, 256):
                row = measure(env, SECRET, cipher, key_bits, SIZES[0], reps=3, warmup=1)
                self.assertEqual(len(row), len(HEADER))
                self.assertEqual(row[:4], [cipher, key_bits, SIZES[0], 3])
                self.assertGreater(float(row[HEADER.index("cipher_median_us")]), 0)
                self.assertGreater(float(row[HEADER.index("total_median_us")]), 0)

    def test_bare_cipher_pass_is_cheaper_than_full_seal_and_open(self):
        env = Envelope(SECRET)
        row = measure(env, SECRET, "aes", 128, 250, reps=50, warmup=5)
        self.assertLess(float(row[HEADER.index("cipher_median_us")]),
                        float(row[HEADER.index("total_median_us")]))

    def test_percentile(self):
        self.assertEqual(percentile([5, 1, 3, 2, 4], 95), 5)
        self.assertEqual(percentile([7], 95), 7)


class SummarizeTest(unittest.TestCase):
    def test_joins_transmission_with_compute(self):
        compute = [{"cipher": "aes", "key_bits": "128", "size": "50", "total_median_us": "100"}]
        tx = [{"channel": "rest", "cipher": "aes", "key_bits": "128", "size": "50",
               "delay_us": d, "wire_bytes": "124"} for d in ("10", "20", "30")]
        rows = summarize(compute, tx)
        self.assertEqual(len(rows), 1)
        channel, cipher, bits, size, n, median, p95, wire, comp, total = rows[0]
        self.assertEqual((channel, cipher, bits, size, n), ("rest", "aes", 128, 50, 3))
        self.assertEqual((median, wire, comp, total), ("20.00", 124, "100.00", "120.00"))


if __name__ == "__main__":
    unittest.main()
