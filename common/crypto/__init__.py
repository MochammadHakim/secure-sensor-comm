from .aes_ctr import AesCtr
from .speck_ctr import SpeckCtr

CIPHERS = {"aes": AesCtr, "speck": SpeckCtr}
KEY_BITS = (128, 256)


def get_cipher(name, key):
    """Return a cipher object for `name` ("aes" or "speck") and a 16/32-byte key."""
    try:
        cls = CIPHERS[name]
    except KeyError:
        raise ValueError("unknown cipher: %r" % (name,)) from None
    return cls(key)
