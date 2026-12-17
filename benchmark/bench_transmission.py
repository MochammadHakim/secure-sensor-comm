"""Transmission delay benchmark over the real channels: MQTT (to M02) and REST (to M03).

For every cipher, key size, message size and channel it sends messages one at a time.
The sender stamps t_send right before the send call (after encryption). The receiver
stamps tr as soon as the message arrives (before decryption) and returns it in an
encrypted ack. Delay = tr - t_send. Sender and receivers share the host clock.

Needs the stack running (docker compose up -d), then:
    docker compose run --rm bench-tx
"""

import argparse
import csv
import itertools
import json
import threading
import time
from pathlib import Path

import requests

from benchmark.bench_compute import SIZES
from common import mqtt_util
from common.config import CIPHER_NAMES, KEY_BITS_CHOICES, load_settings
from common.crypto.envelope import Envelope, EnvelopeError
from common.message import sized_json

ACK_TIMEOUT_S = 5.0
HEADER = ["channel", "cipher", "key_bits", "size", "seq", "delay_us", "wire_bytes"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reps", type=int, default=200, help="measured messages per configuration")
    parser.add_argument("--warmup", type=int, default=10, help="discarded messages per configuration")
    parser.add_argument("--out", default="results/transmission.csv")
    args = parser.parse_args()

    settings = load_settings()
    env = Envelope(settings.secret)
    cond = threading.Condition()
    arrivals = {}

    def on_message(client, userdata, msg):
        try:
            ack, _, _ = env.open_json_ex(msg.payload.decode("ascii", "replace"))
        except EnvelopeError:
            return
        if not isinstance(ack, dict):
            return
        with cond:
            arrivals[ack.get("n")] = ack.get("tr")
            cond.notify_all()

    client = mqtt_util.connect(settings, "bench", [mqtt_util.TOPIC_BENCH_ACK], on_message, wait=30)
    session = requests.Session()
    rest_url = settings.m03_url + "/api/v1/bench"
    headers = {"Content-Type": "application/json"}

    def probe_mqtt(token, n):
        t_send = time.time_ns()
        client.publish(mqtt_util.TOPIC_BENCH, token, qos=mqtt_util.QOS)
        with cond:
            if cond.wait_for(lambda: n in arrivals, timeout=ACK_TIMEOUT_S):
                return t_send, arrivals.pop(n)
        return t_send, None

    def probe_rest(token, n):
        body = json.dumps({"msg": token})  # serialized before the clock starts
        t_send = time.time_ns()
        try:
            resp = session.post(rest_url, data=body, headers=headers, timeout=ACK_TIMEOUT_S)
            resp.raise_for_status()
            ack, _, _ = env.open_json_ex(resp.json()["msg"])
        except (requests.RequestException, EnvelopeError, KeyError, ValueError):
            return t_send, None
        return t_send, ack.get("tr") if ack.get("n") == n else None

    probes = {"mqtt": probe_mqtt, "rest": probe_rest}
    counter = itertools.count(1)
    lost = 0
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(HEADER)
        for cipher in CIPHER_NAMES:
            for key_bits in KEY_BITS_CHOICES:
                for size in SIZES:
                    for channel, probe in probes.items():
                        kept = []
                        for i in range(args.warmup + args.reps):
                            n = next(counter)
                            token = env.seal(sized_json({"s": "M01", "n": n}, size), cipher, key_bits)
                            t_send, tr = probe(token, n)
                            if tr is None:
                                lost += 1
                            elif i >= args.warmup:
                                kept.append([channel, cipher, key_bits, size, n,
                                             "%.2f" % ((tr - t_send) / 1000), len(token)])
                        writer.writerows(kept)
                        delays = sorted(float(r[5]) for r in kept)
                        median = delays[len(delays) // 2] if delays else float("nan")
                        print("%-4s %-5s %d bits %3d B  median %8.1f us  (%d/%d kept)"
                              % (channel, cipher, key_bits, size, median, len(kept), args.reps), flush=True)
    print("wrote %s; lost probes (timeout/invalid ack): %d" % (out, lost))


if __name__ == "__main__":
    main()
