"""Speck128/128 and Speck128/256 in CTR mode (pure Python).

Reference: Beaulieu et al., "The SIMON and SPECK Families of Lightweight
Block Ciphers", 2013. Educational implementation: not constant-time, do not
use in production.

Counter block layout (same as AES-CTR in aes_ctr.py):
    nonce (8 bytes) || counter (8 bytes, big-endian, starts at 0)
The block is read as two 64-bit big-endian words (x, y) = (nonce, counter).
"""

MASK = (1 << 64) - 1
BLOCK_LEN = 16


def _ror(v, r):
    return ((v >> r) | (v << (64 - r))) & MASK


def _rol(v, r):
    return ((v << r) | (v >> (64 - r))) & MASK


def expand_key(words):
    """Return the round keys.

    words = [k0, l0, l1, ...] (least significant word first).
    2 words = Speck128/128 (32 rounds), 4 words = Speck128/256 (34 rounds).
    """
    rounds = {2: 32, 4: 34}[len(words)]
    k = words[0]
    l = list(words[1:])
    round_keys = [k]
    for i in range(rounds - 1):
        new_l = ((k + _ror(l[i], 8)) & MASK) ^ i
        k = _rol(k, 3) ^ new_l
        l.append(new_l)
        round_keys.append(k)
    return round_keys


def encrypt_block(x, y, round_keys):
    """Encrypt one block given as two 64-bit words (x, y)."""
    for k in round_keys:
        x = ((_ror(x, 8) + y) & MASK) ^ k
        y = _rol(y, 3) ^ x
    return x, y


class SpeckCtr:
    name = "speck"

    def __init__(self, key):
        if len(key) not in (16, 32):
            raise ValueError("Speck key must be 16 or 32 bytes")
        self.key_bits = len(key) * 8
        words = [int.from_bytes(key[i:i + 8], "little") for i in range(0, len(key), 8)]
        self._round_keys = expand_key(words)

    def xcrypt(self, nonce, data):
        """CTR encrypt/decrypt (same operation)."""
        if len(nonce) != 8:
            raise ValueError("nonce must be 8 bytes")
        nonce_word = int.from_bytes(nonce, "big")
        out = []
        for counter, off in enumerate(range(0, len(data), BLOCK_LEN)):
            x, y = encrypt_block(nonce_word, counter, self._round_keys)
            keystream = x.to_bytes(8, "big") + y.to_bytes(8, "big")
            chunk = data[off:off + BLOCK_LEN]
            ks = int.from_bytes(keystream[:len(chunk)], "big")
            out.append((int.from_bytes(chunk, "big") ^ ks).to_bytes(len(chunk), "big"))
        return b"".join(out)
