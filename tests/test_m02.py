import base64
import unittest

from common import mqtt_util
from common.crypto.envelope import Envelope
from m02.main import Sensor2, process

SECRET = bytes(range(32))


class Sensor2Test(unittest.TestCase):
    def test_default_k_and_commands(self):
        s = Sensor2()
        self.assertEqual(s.k, 0.5)
        self.assertEqual(s.handle("INC01"), (True, 0.6))
        self.assertEqual(s.handle("DEC02"), (True, 0.4))

    def test_rejected_commands_keep_k(self):
        s = Sensor2()
        for bad in ("HELLO", "", None):
            self.assertEqual(s.handle(bad), (False, 0.5))

    def test_reading_is_within_formula_range(self):
        s = Sensor2()
        for _ in range(200):
            t2, k = s.read()
            self.assertEqual(k, 0.5)
            self.assertTrue(5 <= t2 <= 0.5 * 128 + 5)


class ProcessTest(unittest.TestCase):
    def setUp(self):
        self.env = Envelope(SECRET)
        self.sensor = Sensor2()

    def cmd(self, c, cipher="speck", bits=128):
        token = self.env.seal_json({"s": "M01", "n": 3, "c": c, "ts": 1}, cipher, bits)
        return process(mqtt_util.TOPIC_CMD, token, 0, self.env, self.sensor)

    def test_command_updates_k_and_acks_encrypted(self):
        topic, reply = self.cmd("INC02")
        ack, cipher, bits = self.env.open_json_ex(reply)
        self.assertEqual(topic, mqtt_util.TOPIC_ACK)
        self.assertEqual((ack["n"], ack["c"], ack["ok"], ack["k"]), (3, "INC02", True, 0.7))
        self.assertEqual((cipher, bits), ("speck", 128))
        self.assertEqual(self.sensor.k, 0.7)

    def test_unknown_command_is_rejected_in_the_ack(self):
        _, reply = self.cmd("HELLO", "aes", 256)
        ack = self.env.open_json(reply)
        self.assertEqual((ack["ok"], ack["k"]), (False, 0.5))
        self.assertEqual(self.sensor.k, 0.5)

    def test_non_string_command_is_rejected(self):
        token = self.env.seal_json({"s": "M01", "n": 1, "c": 123}, "aes", 128)
        _, reply = process(mqtt_util.TOPIC_CMD, token, 0, self.env, self.sensor)
        self.assertFalse(self.env.open_json(reply)["ok"])

    def test_bench_probe_returns_arrival_time(self):
        token = self.env.seal_json({"s": "M01", "n": 9}, "aes", 128)
        topic, reply = process(mqtt_util.TOPIC_BENCH, token, 555, self.env, self.sensor)
        self.assertEqual(topic, mqtt_util.TOPIC_BENCH_ACK)
        self.assertEqual(self.env.open_json(reply), {"n": 9, "tr": 555})

    def test_invalid_messages_are_dropped(self):
        good = self.env.seal_json({"s": "M01", "n": 1, "c": "INC01"}, "aes", 128)
        raw = bytearray(base64.b64decode(good))
        raw[-1] ^= 1
        tampered = base64.b64encode(bytes(raw)).decode()
        foreign = Envelope(bytes(32)).seal_json({"s": "M01", "n": 1, "c": "INC01"}, "aes", 128)
        for token in (tampered, foreign, "garbage"):
            self.assertIsNone(process(mqtt_util.TOPIC_CMD, token, 0, self.env, self.sensor))
        self.assertEqual(self.sensor.k, 0.5)

    def test_unknown_topic_and_non_object_payload_are_ignored(self):
        token = self.env.seal_json({"s": "M01", "n": 1}, "aes", 128)
        self.assertIsNone(process("kkd/other", token, 0, self.env, self.sensor))
        listing = self.env.seal_json([1, 2], "aes", 128)
        self.assertIsNone(process(mqtt_util.TOPIC_CMD, listing, 0, self.env, self.sensor))


if __name__ == "__main__":
    unittest.main()
