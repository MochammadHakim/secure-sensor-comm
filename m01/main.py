"""M01: temperature sensor 1.

Sends T1 = rand*5 + 40 to M03 over REST (encrypted). Strings typed in the terminal
are sent to M02 over MQTT (encrypted); M02's acknowledgement is printed.

    python -m m01.main                 # run sensor + interactive command prompt
    python -m m01.main --send INC01    # send command(s), wait for the ack(s), exit
"""

import argparse
import itertools
import os
import queue
import sys
import threading
import time

import requests

from common import logic, mqtt_util
from common.config import load_settings
from common.crypto.envelope import Envelope, EnvelopeError
from common.message import now_us

ACK_TIMEOUT_S = 5.0
MAX_CMD_LEN = 32


def sensor_loop(settings, envelope, seq):
    session = requests.Session()
    url = settings.m03_url + "/api/v1/sensor"
    while True:
        t1 = logic.temp_m01()
        try:
            token = envelope.seal_json({"s": "M01", "n": next(seq), "t": round(t1, 2)},
                                       settings.cipher, settings.key_bits)
            resp = session.post(url, json={"msg": token}, timeout=3)
            resp.raise_for_status()
            envelope.open_json(resp.json()["msg"])  # verify M03's encrypted ack
            print("M01: T1=%.2f -> M03 ok" % t1, flush=True)
        except (requests.RequestException, EnvelopeError, KeyError, ValueError) as exc:
            print("M01: send to M03 failed: %s" % exc, flush=True)
        time.sleep(settings.interval_s)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--send", nargs="+", metavar="CMD", help="send these commands to M02, then exit")
    args = parser.parse_args(argv)

    settings = load_settings()
    envelope = Envelope(settings.secret)
    acks = queue.Queue()
    seq = itertools.count(1)

    def on_message(client, userdata, msg):
        try:
            ack, _, _ = envelope.open_json_ex(msg.payload.decode("ascii", "replace"))
        except EnvelopeError as exc:
            print("M01: dropped invalid ack: %s" % exc, flush=True)
            return
        if not isinstance(ack, dict):
            return
        acks.put(ack)
        print("M01: ack from M02: command %r %s, k=%s" % (
            ack.get("c"), "applied" if ack.get("ok") else "REJECTED", ack.get("k")), flush=True)

    # --send runs next to the live m01 service: a shared client id would make the broker
    # kick one of them off ("session taken over").
    client_id = "m01-cli-%d" % os.getpid() if args.send else "m01"
    client = mqtt_util.connect(settings, client_id, [mqtt_util.TOPIC_ACK], on_message, wait=30)

    def send_command(cmd):
        n = next(seq)
        token = envelope.seal_json({"s": "M01", "n": n, "c": cmd, "ts": now_us()},
                                   settings.cipher, settings.key_bits)
        client.publish(mqtt_util.TOPIC_CMD, token, qos=mqtt_util.QOS)
        return n

    if args.send:
        failed = False
        for cmd in args.send:
            n = send_command(cmd[:MAX_CMD_LEN].upper())
            try:
                while acks.get(timeout=ACK_TIMEOUT_S).get("n") != n:
                    pass
            except queue.Empty:
                print("M01: no ack for %r" % cmd, flush=True)
                failed = True
        return 1 if failed else 0

    threading.Thread(target=sensor_loop, args=(settings, envelope, seq), daemon=True).start()
    print("M01 up: cipher=%s key=%d bits. Type DEC01, DEC02, INC01 or INC02 and press Enter."
          % (settings.cipher, settings.key_bits), flush=True)
    for line in sys.stdin:
        cmd = line.strip().upper()
        if not cmd:
            continue
        if len(cmd) > MAX_CMD_LEN:
            print("M01: command too long (max %d)" % MAX_CMD_LEN, flush=True)
            continue
        send_command(cmd)
    threading.Event().wait()  # stdin closed (no terminal attached): keep sending sensor data
    return 0


if __name__ == "__main__":
    sys.exit(main())
