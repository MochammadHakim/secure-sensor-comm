"""Runtime settings read from environment variables."""

import os
from dataclasses import dataclass

CIPHER_NAMES = ("aes", "speck")
KEY_BITS_CHOICES = (128, 256)


@dataclass(frozen=True)
class Settings:
    secret: bytes
    cipher: str
    key_bits: int
    mqtt_host: str
    mqtt_port: int
    m03_url: str
    interval_s: float


def load_settings(environ=None):
    """Build Settings from `environ` (defaults to os.environ); raise ValueError if invalid."""
    env = os.environ if environ is None else environ
    try:
        secret = bytes.fromhex(env["SHARED_SECRET"].strip())
    except KeyError:
        raise ValueError("SHARED_SECRET is not set (see .env.example)") from None
    except ValueError:
        raise ValueError("SHARED_SECRET must be a hex string") from None
    if len(secret) < 16:
        raise ValueError("SHARED_SECRET must be at least 32 hex characters")

    cipher = env.get("CIPHER", "aes").strip().lower()
    if cipher not in CIPHER_NAMES:
        raise ValueError("CIPHER must be one of %s" % (CIPHER_NAMES,))
    try:
        key_bits = int(env.get("KEY_BITS", "128"))
    except ValueError:
        raise ValueError("KEY_BITS must be an integer") from None
    if key_bits not in KEY_BITS_CHOICES:
        raise ValueError("KEY_BITS must be one of %s" % (KEY_BITS_CHOICES,))

    return Settings(
        secret=secret,
        cipher=cipher,
        key_bits=key_bits,
        mqtt_host=env.get("MQTT_HOST", "mosquitto"),
        mqtt_port=int(env.get("MQTT_PORT", "1883")),
        m03_url=env.get("M03_URL", "http://m03:5000").rstrip("/"),
        interval_s=float(env.get("INTERVAL_S", "2")),
    )
