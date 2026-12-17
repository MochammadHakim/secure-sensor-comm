"""M03: the server. Receives encrypted sensor states over REST and shows Tf."""

import math
import threading
import time

from flask import Flask, jsonify, render_template, request

from common import logic
from common.crypto.envelope import Envelope, EnvelopeError

STALE_S = 10.0  # a reading older than this is treated as missing
SOURCES = ("M01", "M02")


def create_app(envelope, stale_s=STALE_S):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    readings = {}  # src -> (temperature, monotonic time received)
    lock = threading.Lock()

    def decode_request():
        """Return (payload, cipher, key_bits, error_response)."""
        body = request.get_json(silent=True)
        token = body.get("msg") if isinstance(body, dict) else None
        if not isinstance(token, str):
            return None, None, None, (jsonify(error="body must be JSON with a 'msg' string"), 400)
        try:
            payload, cipher, key_bits = envelope.open_json_ex(token)
        except EnvelopeError:
            return None, None, None, (jsonify(error="invalid or unauthenticated message"), 400)
        if not isinstance(payload, dict):
            return None, None, None, (jsonify(error="payload must be a JSON object"), 400)
        return payload, cipher, key_bits, None

    def reply(obj, cipher, key_bits):
        return jsonify(msg=envelope.seal_json(obj, cipher, key_bits))

    def snapshot():
        now = time.monotonic()
        with lock:
            fresh = {s: v[0] for s, v in readings.items() if now - v[1] <= stale_s}
        t1, t2 = fresh.get("M01"), fresh.get("M02")
        if t1 is None or t2 is None:
            return {"status": "WAITING", "t1": t1, "t2": t2, "td": None, "tf": None}
        td, tf, error = logic.combine(t1, t2)
        return {"status": "ERROR" if error else "OK", "t1": t1, "t2": t2, "td": td, "tf": tf}

    @app.post("/api/v1/sensor")
    def sensor():
        payload, cipher, key_bits, err = decode_request()
        if err:
            return err
        src, temp = payload.get("s"), payload.get("t")
        if src not in SOURCES or isinstance(temp, bool) or not isinstance(temp, (int, float)) \
                or not math.isfinite(temp):
            return jsonify(error="payload needs s in M01/M02 and a finite number t"), 400
        with lock:
            readings[src] = (float(temp), time.monotonic())
        return reply({"ok": True, "n": payload.get("n")}, cipher, key_bits)

    @app.post("/api/v1/bench")
    def bench():
        tr = time.time_ns()  # taken first, before any decryption work
        payload, cipher, key_bits, err = decode_request()
        if err:
            return err
        return reply({"n": payload.get("n"), "tr": tr}, cipher, key_bits)

    @app.get("/api/v1/status")
    def status():
        return jsonify(snapshot())

    @app.get("/")
    def index():
        return render_template("index.html", s=snapshot())

    return app


def create_app_from_env():
    from common.config import load_settings
    return create_app(Envelope(load_settings().secret))
