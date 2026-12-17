"""AES-128/256 in CTR mode (library implementation).

Counter block layout: nonce (8 bytes) || counter (8 bytes, big-endian, from 0),
identical to speck_ctr.py. pycryptodome installs as `Crypto`, pycryptodomex
as `Cryptodome`; either works.
"""

try:
    from Crypto.Cipher import AES
except ImportError:  # pycryptodomex
    from Cryptodome.Cipher import AES


class AesCtr:
    name = "aes"

    def __init__(self, key):
        if len(key) not in (16, 32):
            raise ValueError("AES key must be 16 or 32 bytes")
        self.key_bits = len(key) * 8
        self._key = bytes(key)

    def xcrypt(self, nonce, data):
        """CTR encrypt/decrypt (same operation)."""
        if len(nonce) != 8:
            raise ValueError("nonce must be 8 bytes")
        return AES.new(self._key, AES.MODE_CTR, nonce=nonce).encrypt(data)
