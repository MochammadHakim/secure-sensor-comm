import base64
import unittest

from common.crypto.envelope import OVERHEAD, Envelope, EnvelopeError

SECRET = bytes(range(32))
SIZES = (50, 100, 150, 200, 250)


class EnvelopeTest(unittest.TestCase):
    def setUp(self):
        self.env = Envelope(SECRET)

    def test_roundtrip_all_configs(self):
        for cipher in ("aes", "speck"):
            for key_bits in (128, 256):
                for n in SIZES:
                    msg = bytes((i * 3) % 256 for i in range(n))
                    token = self.env.seal(msg, cipher, key_bits)
                    self.assertEqual(self.env.open(token), msg)

    def test_overhead_and_length(self):
        token = self.env.seal(b"x" * 50, "aes", 128)
        self.assertEqual(len(base64.b64decode(token)), 50 + OVERHEAD)

    def test_nonce_is_fresh(self):
        self.assertNotEqual(self.env.seal(b"hello", "aes", 128), self.env.seal(b"hello", "aes", 128))

    def test_fixed_nonce_is_deterministic(self):
        nonce = bytes(8)
        a = self.env.seal(b"hello", "speck", 256, nonce=nonce)
        b = self.env.seal(b"hello", "speck", 256, nonce=nonce)
        self.assertEqual(a, b)

    def test_any_modified_byte_is_rejected(self):
        for cipher in ("aes", "speck"):
            raw = bytearray(base64.b64decode(self.env.seal(b"x" * 50, cipher, 128)))
            for i in range(len(raw)):
                bad = bytearray(raw)
                bad[i] ^= 0x01
                with self.assertRaises(EnvelopeError):
                    self.env.open(base64.b64encode(bytes(bad)).decode())

    def test_wrong_secret_is_rejected(self):
        token = self.env.seal(b"hello", "aes", 256)
        with self.assertRaises(EnvelopeError):
            Envelope(bytes(32)).open(token)

    def test_garbage_is_rejected(self):
        for bad in ("", "!!!notbase64!!!", "AAAA", None, 123, base64.b64encode(bytes(OVERHEAD)).decode()):
            with self.assertRaises(EnvelopeError):
                self.env.open(bad)

    def test_json_roundtrip(self):
        obj = {"src": "M01", "seq": 7, "t": 41.25}
        token = self.env.seal_json(obj, "speck", 128)
        self.assertEqual(self.env.open_json(token), obj)

    def test_bad_arguments(self):
        with self.assertRaises(ValueError):
            self.env.seal(b"x", "des", 128)
        with self.assertRaises(ValueError):
            self.env.seal(b"x", "aes", 192)
        with self.assertRaises(ValueError):
            Envelope(b"short")


if __name__ == "__main__":
    unittest.main()
