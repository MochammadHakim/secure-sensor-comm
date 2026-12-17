import unittest

from common.crypto.speck_ctr import SpeckCtr, encrypt_block, expand_key

# Test vectors from the Speck paper (words listed most significant first).
VECTORS = [
    (  # Speck128/128
        [0x0f0e0d0c0b0a0908, 0x0706050403020100],
        (0x6c61766975716520, 0x7469206564616d20),
        (0xa65d985179783265, 0x7860fedf5c570d18),
    ),
    (  # Speck128/256
        [0x1f1e1d1c1b1a1918, 0x1716151413121110, 0x0f0e0d0c0b0a0908, 0x0706050403020100],
        (0x65736f6874206e49, 0x202e72656e6f6f70),
        (0x4109010405c0f53e, 0x4eeeb48d9c188f43),
    ),
]


class SpeckBlockTest(unittest.TestCase):
    def test_paper_vectors(self):
        for words, pt, ct in VECTORS:
            rks = expand_key(list(reversed(words)))
            self.assertEqual(encrypt_block(pt[0], pt[1], rks), ct)

    def test_round_counts(self):
        self.assertEqual(len(expand_key([1, 2])), 32)
        self.assertEqual(len(expand_key([1, 2, 3, 4])), 34)


class SpeckCtrTest(unittest.TestCase):
    NONCE = bytes(range(8))

    def test_roundtrip_all_sizes(self):
        for key_len in (16, 32):
            c = SpeckCtr(bytes(range(key_len)))
            for n in list(range(0, 40)) + [50, 100, 150, 200, 250]:
                data = bytes((i * 7) % 256 for i in range(n))
                enc = c.xcrypt(self.NONCE, data)
                self.assertEqual(len(enc), n)
                self.assertEqual(c.xcrypt(self.NONCE, enc), data)

    def test_matches_manual_ctr(self):
        key = bytes(range(32))
        c = SpeckCtr(key)
        words = [int.from_bytes(key[i:i + 8], "little") for i in range(0, 32, 8)]
        rks = expand_key(words)
        data = bytes(range(250))
        ks = b""
        for blk in range(16):
            x, y = encrypt_block(int.from_bytes(self.NONCE, "big"), blk, rks)
            ks += x.to_bytes(8, "big") + y.to_bytes(8, "big")
        expected = bytes(a ^ b for a, b in zip(data, ks))
        self.assertEqual(c.xcrypt(self.NONCE, data), expected)

    def test_nonce_changes_output(self):
        c = SpeckCtr(bytes(16))
        data = bytes(50)
        self.assertNotEqual(c.xcrypt(b"\x00" * 8, data), c.xcrypt(b"\x00" * 7 + b"\x01", data))

    def test_rejects_bad_key_and_nonce(self):
        with self.assertRaises(ValueError):
            SpeckCtr(bytes(24))
        with self.assertRaises(ValueError):
            SpeckCtr(bytes(16)).xcrypt(b"short", b"x")


if __name__ == "__main__":
    unittest.main()
