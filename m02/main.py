"""M02: temperature sensor 2.

Receives encrypted commands from M01 over MQTT (changes k) and sends T2 = k*ADC + 5
to M03 over REST, encrypted.
"""

import threading
import time

import requests

from common import logic, mqtt_util
from common.config import load_settings
from common.crypto.envelope import Envelope, EnvelopeError
from common.message import now_us


class Sensor2:
    def __init__(self):
        self._k = logic.K_DEFAULT
        self._lock = threading.Lock()

    @property
    def k(self):
        with self._lock:
            return self._k

    def handle(self, cmd):
        """Apply a command. Returns (accepted, k)."""
        with self._lock:
            new_k = logic.apply_command(self._k, cmd)
            if new_k is None:
                return False, self._k
            self._k = new_k
            return True, new_k

    def read(self):
        """Return (T2, k) for a fresh random ADC value."""
        k = self.k
        return logic.temp_m02(k, logic.random_adc()), k


def process(topic, token, tr_ns, envelope, sensor):
    """Handle one MQTT message. Returns (reply_topic, reply_token) or None."""
    try:
        msg, cipher, key_bits = envelope.open_json_ex(token)
    except EnvelopeError as exc:
        print("M02: dropped invalid message on %s: %s" % (topic, exc), flush=True)
        return None
    if not isinstance(msg, dict):
        return None
    n = msg.get("n")
    if topic == mqtt_util.TOPIC_BENCH:
        return mqtt_util.TOPIC_BENCH_ACK, envelope.seal_json({"n": n, "tr": tr_ns}, cipher, key_bits)
    if topic == mqtt_util.TOPIC_CMD:
        cmd = msg.get("c")
        cmd = cmd[:32] if isinstance(cmd, str) else None
        ok, k = sensor.handle(cmd)
        print("M02: command %r %s, k=%.2f" % (cmd, "applied" if ok else "REJECTED", k), flush=True)
        reply = {"s": "M02", "n": n, "c": cmd, "ok": ok, "k": k, "ts": now_us()}
        return mqtt_util.TOPIC_ACK, envelope.seal_json(reply, cipher, key_bits)
    return None


def main():
    settings = load_settings()
    envelope = Envelope(settings.secret)
    sensor = Sensor2()

    def on_message(client, userdata, msg):
        tr_ns = time.time_ns()  # arrival time, before any decryption work
        out = process(msg.topic, msg.payload.decode("ascii", "replace"), tr_ns, envelope, sensor)
        if out:
            client.publish(out[0], out[1], qos=mqtt_util.QOS)

    mqtt_util.connect(settings, "m02", [mqtt_util.TOPIC_CMD, mqtt_util.TOPIC_BENCH], on_message)
    session = requests.Session()
    url = settings.m03_url + "/api/v1/sensor"
    print("M02 up: cipher=%s key=%d bits, M03=%s" % (settings.cipher, settings.key_bits, url), flush=True)

    seq = 0
    while True:
        seq += 1
        t2, k = sensor.read()
        try:
            token = envelope.seal_json({"s": "M02", "n": seq, "t": round(t2, 2)}, settings.cipher, settings.key_bits)
            resp = session.post(url, json={"msg": token}, timeout=3)
            resp.raise_for_status()
            envelope.open_json(resp.json()["msg"])  # verify M03's encrypted ack
            print("M02: T2=%.2f (k=%.2f) -> M03 ok" % (t2, k), flush=True)
        except (requests.RequestException, EnvelopeError, KeyError, ValueError) as exc:
            print("M02: send to M03 failed: %s" % exc, flush=True)
        time.sleep(settings.interval_s)


if __name__ == "__main__":
    main()
