import unittest

try:
    from Crypto.Cipher import AES
except ImportError:
    from Cryptodome.Cipher import AES

from common.crypto.aes_ctr import AesCtr


class AesCtrTest(unittest.TestCase):
    NONCE = bytes(range(8))

    def test_roundtrip_all_sizes(self):
        for key_len in (16, 32):
            c = AesCtr(bytes(range(key_len)))
            for n in list(range(0, 40)) + [50, 100, 150, 200, 250]:
                data = bytes((i * 7) % 256 for i in range(n))
                enc = c.xcrypt(self.NONCE, data)
                self.assertEqual(len(enc), n)
                self.assertEqual(c.xcrypt(self.NONCE, enc), data)

    def test_counter_block_layout(self):
        # Independent check: CTR built by hand from AES-ECB must match,
        # i.e. block i is E_k(nonce || i as 8-byte big-endian).
        for key in (bytes(range(16)), bytes(range(32))):
            ecb = AES.new(key, AES.MODE_ECB)
            data = bytes(range(250))
            ks = b"".join(ecb.encrypt(self.NONCE + i.to_bytes(8, "big")) for i in range(16))
            expected = bytes(a ^ b for a, b in zip(data, ks))
            self.assertEqual(AesCtr(key).xcrypt(self.NONCE, data), expected)

    def test_rejects_bad_key_and_nonce(self):
        with self.assertRaises(ValueError):
            AesCtr(bytes(24))
        with self.assertRaises(ValueError):
            AesCtr(bytes(16)).xcrypt(b"short", b"x")


if __name__ == "__main__":
    unittest.main()
