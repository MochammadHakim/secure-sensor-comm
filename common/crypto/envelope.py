"""Encrypt-then-MAC envelope used on every channel (MQTT and REST).

Wire format (base64 of):
    hdr (2: cipher id, key-size id) || nonce (8) || ciphertext || HMAC-SHA256 (32)
The tag covers hdr || nonce || ciphertext and is verified before decryption.
Keys come from one pre-shared secret (educational; use HKDF in production).
"""

import base64
import binascii
import hashlib
import hmac
import json
import os

from . import get_cipher

_CIPHER_IDS = {"aes": 1, "speck": 2}
_KEYBITS_IDS = {128: 1, 256: 2}
_ID_CIPHERS = {v: k for k, v in _CIPHER_IDS.items()}
_ID_KEYBITS = {v: k for k, v in _KEYBITS_IDS.items()}

HDR_LEN = 2
NONCE_LEN = 8
TAG_LEN = 32
OVERHEAD = HDR_LEN + NONCE_LEN + TAG_LEN


class EnvelopeError(Exception):
    """Raised when a token is malformed or fails authentication."""


def derive_keys(secret, cipher, key_bits):
    """Derive (encryption key, MAC key) from the shared secret; separate per cipher."""
    label = b"kkd-enc-v1-%s-%d" % (cipher.encode("ascii"), key_bits)
    enc = hmac.new(secret, label, hashlib.sha256).digest()
    mac = hmac.new(secret, b"kkd-mac-v1", hashlib.sha256).digest()
    return enc[:key_bits // 8], mac


class Envelope:
    def __init__(self, secret):
        if len(secret) < 16:
            raise ValueError("secret must be at least 16 bytes")
        self._secret = bytes(secret)
        self._cache = {}

    def _keys(self, cipher, key_bits):
        slot = (cipher, key_bits)
        if slot not in self._cache:
            enc, mac = derive_keys(self._secret, cipher, key_bits)
            self._cache[slot] = (get_cipher(cipher, enc), mac)
        return self._cache[slot]

    def seal(self, plaintext, cipher, key_bits, nonce=None):
        """Encrypt and authenticate `plaintext` (bytes); return a base64 str."""
        if cipher not in _CIPHER_IDS or key_bits not in _KEYBITS_IDS:
            raise ValueError("unsupported cipher/key size: %r/%r" % (cipher, key_bits))
        c, mac = self._keys(cipher, key_bits)
        nonce = os.urandom(NONCE_LEN) if nonce is None else nonce
        body = bytes([_CIPHER_IDS[cipher], _KEYBITS_IDS[key_bits]]) + nonce + c.xcrypt(nonce, plaintext)
        tag = hmac.new(mac, body, hashlib.sha256).digest()
        return base64.b64encode(body + tag).decode("ascii")

    def open(self, token):
        """Verify and decrypt a token; return plaintext bytes."""
        return self.open_ex(token)[0]

    def open_ex(self, token):
        """Like open(), but return (plaintext, cipher, key_bits) from the header."""
        try:
            raw = base64.b64decode(token, validate=True)
        except (binascii.Error, ValueError, TypeError):
            raise EnvelopeError("invalid base64") from None
        if len(raw) < OVERHEAD:
            raise EnvelopeError("token too short")
        cipher = _ID_CIPHERS.get(raw[0])
        key_bits = _ID_KEYBITS.get(raw[1])
        if cipher is None or key_bits is None:
            raise EnvelopeError("unknown cipher or key size")
        c, mac = self._keys(cipher, key_bits)
        body, tag = raw[:-TAG_LEN], raw[-TAG_LEN:]
        if not hmac.compare_digest(tag, hmac.new(mac, body, hashlib.sha256).digest()):
            raise EnvelopeError("authentication failed")
        plaintext = c.xcrypt(body[HDR_LEN:HDR_LEN + NONCE_LEN], body[HDR_LEN + NONCE_LEN:])
        return plaintext, cipher, key_bits

    def seal_json(self, obj, cipher, key_bits):
        return self.seal(json.dumps(obj, separators=(",", ":")).encode("utf-8"), cipher, key_bits)

    def open_json(self, token):
        return self.open_json_ex(token)[0]

    def open_json_ex(self, token):
        """Return (object, cipher, key_bits) for a JSON payload."""
        plaintext, cipher, key_bits = self.open_ex(token)
        try:
            return json.loads(plaintext.decode("utf-8")), cipher, key_bits
        except (UnicodeDecodeError, ValueError):
            raise EnvelopeError("payload is not valid JSON") from None
