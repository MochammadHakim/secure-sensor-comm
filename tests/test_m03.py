import base64
import unittest

from common.crypto.envelope import Envelope
from m03.app import create_app

SECRET = bytes(range(32))


class M03Test(unittest.TestCase):
    def setUp(self):
        self.env = Envelope(SECRET)
        self.client = create_app(self.env).test_client()

    def post(self, path, payload, cipher="aes", bits=128):
        return self.client.post(path, json={"msg": self.env.seal_json(payload, cipher, bits)})

    def send(self, src, t):
        resp = self.post("/api/v1/sensor", {"s": src, "n": 1, "t": t})
        self.assertEqual(resp.status_code, 200)
        return resp

    def status(self):
        return self.client.get("/api/v1/status").get_json()

    def test_waits_until_both_sensors_reported(self):
        self.assertEqual(self.status()["status"], "WAITING")
        self.send("M01", 40)
        self.assertEqual(self.status()["status"], "WAITING")

    def test_close_readings_give_average(self):
        self.send("M01", 40)
        self.send("M02", 38)
        s = self.status()
        self.assertEqual((s["status"], s["td"], s["tf"]), ("OK", 2, 39))

    def test_large_difference_is_error(self):
        self.send("M01", 40)
        self.send("M02", 30)
        s = self.status()
        self.assertEqual((s["status"], s["tf"]), ("ERROR", 0))

    def test_difference_of_exactly_five_is_error(self):
        self.send("M01", 40)
        self.send("M02", 35)
        self.assertEqual(self.status()["status"], "ERROR")

    def test_stale_readings_are_ignored(self):
        client = create_app(self.env, stale_s=-1).test_client()
        for src in ("M01", "M02"):
            client.post("/api/v1/sensor", json={"msg": self.env.seal_json({"s": src, "n": 1, "t": 40}, "aes", 128)})
        self.assertEqual(client.get("/api/v1/status").get_json()["status"], "WAITING")

    def test_reply_is_encrypted_with_the_requests_cipher(self):
        resp = self.post("/api/v1/sensor", {"s": "M01", "n": 7, "t": 40}, "speck", 256)
        ack, cipher, bits = self.env.open_json_ex(resp.get_json()["msg"])
        self.assertEqual((ack, cipher, bits), ({"ok": True, "n": 7}, "speck", 256))

    def test_every_cipher_and_key_size_is_accepted(self):
        for cipher in ("aes", "speck"):
            for bits in (128, 256):
                resp = self.post("/api/v1/sensor", {"s": "M01", "n": 1, "t": 40}, cipher, bits)
                self.assertEqual(resp.status_code, 200)

    def test_tampered_or_foreign_messages_are_rejected(self):
        raw = bytearray(base64.b64decode(self.env.seal_json({"s": "M01", "n": 1, "t": 40}, "aes", 128)))
        raw[12] ^= 1
        tampered = base64.b64encode(bytes(raw)).decode()
        foreign = Envelope(bytes(32)).seal_json({"s": "M01", "n": 1, "t": 40}, "aes", 128)
        for token in (tampered, foreign, "garbage"):
            resp = self.client.post("/api/v1/sensor", json={"msg": token})
            self.assertEqual(resp.status_code, 400)
        self.assertEqual(self.status()["status"], "WAITING")

    def test_plaintext_body_is_rejected(self):
        for body in ({"s": "M01", "n": 1, "t": 40}, {"msg": 5}, [1, 2], None):
            resp = self.client.post("/api/v1/sensor", json=body)
            self.assertEqual(resp.status_code, 400)
        resp = self.client.post("/api/v1/sensor", data="not json", content_type="application/json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(self.status()["status"], "WAITING")

    def test_bad_payloads_are_rejected(self):
        bad = [{"s": "M09", "n": 1, "t": 40}, {"s": "M01", "n": 1, "t": "hot"},
               {"s": "M01", "n": 1, "t": True}, {"s": "M01", "n": 1}, [1, 2]]
        for payload in bad:
            self.assertEqual(self.post("/api/v1/sensor", payload).status_code, 400, payload)
        self.assertEqual(self.status()["status"], "WAITING")

    def test_oversized_body_is_rejected(self):
        resp = self.client.post("/api/v1/sensor", data=b"x" * 20000, content_type="application/json")
        self.assertEqual(resp.status_code, 413)

    def test_bench_returns_arrival_time_and_keeps_state_untouched(self):
        resp = self.post("/api/v1/bench", {"s": "M01", "n": 9})
        ack = self.env.open_json(resp.get_json()["msg"])
        self.assertEqual(ack["n"], 9)
        self.assertGreater(ack["tr"], 1_600_000_000_000_000_000)
        self.assertEqual(self.status()["status"], "WAITING")

    def test_page_shows_result_and_error(self):
        self.send("M01", 40)
        self.send("M02", 38)
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("39.00", page)
        self.send("M02", 30)
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("ERROR", page)


if __name__ == "__main__":
    unittest.main()
