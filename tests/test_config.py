import unittest

from common.config import load_settings

GOOD = {"SHARED_SECRET": "ab" * 32}


class ConfigTest(unittest.TestCase):
    def test_defaults(self):
        s = load_settings(GOOD)
        self.assertEqual(s.secret, bytes.fromhex("ab" * 32))
        self.assertEqual((s.cipher, s.key_bits), ("aes", 128))
        self.assertEqual((s.mqtt_host, s.mqtt_port), ("mosquitto", 1883))
        self.assertEqual(s.m03_url, "http://m03:5000")

    def test_overrides(self):
        s = load_settings({**GOOD, "CIPHER": "SPECK", "KEY_BITS": "256", "M03_URL": "http://x:1/"})
        self.assertEqual((s.cipher, s.key_bits, s.m03_url), ("speck", 256, "http://x:1"))

    def test_invalid_values_are_rejected(self):
        bad_envs = [
            {},                                          # no secret
            {"SHARED_SECRET": "zz" * 32},                # not hex
            {"SHARED_SECRET": "ab" * 8},                 # too short
            {**GOOD, "CIPHER": "des"},
            {**GOOD, "KEY_BITS": "192"},
            {**GOOD, "KEY_BITS": "many"},
        ]
        for env in bad_envs:
            with self.assertRaises(ValueError, msg=env):
                load_settings(env)


if __name__ == "__main__":
    unittest.main()
