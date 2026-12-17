"""Computational delay benchmark.

Times one seal() (encrypt + HMAC + base64) and one open() (verify + decrypt) per message,
for every cipher, key size and message size. Also times the bare CTR cipher pass alone
(cipher_median_us, no HMAC or base64), which is where key-size differences show up.

    python -m benchmark.bench_compute --reps 1000
"""

import argparse
import csv
import os
import statistics
import time
from pathlib import Path

from common.config import CIPHER_NAMES, KEY_BITS_CHOICES
from common.crypto import get_cipher
from common.crypto.envelope import Envelope, derive_keys
from common.message import sized_json

SIZES = (50, 100, 150, 200, 250)
HEADER = ["cipher", "key_bits", "size", "reps", "enc_median_us", "enc_p95_us",
          "dec_median_us", "dec_p95_us", "total_median_us", "cipher_median_us"]


def percentile(values, p):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(p / 100 * (len(ordered) - 1)))]


def measure(env, secret, cipher, key_bits, size, reps, warmup):
    plain = sized_json({"s": "M01", "n": 1}, size)
    bare = get_cipher(cipher, derive_keys(secret, cipher, key_bits)[0])  # CTR cipher without HMAC/base64
    nonce = bytes(8)
    for _ in range(warmup):  # also builds the cached key schedule outside the timed region
        env.open(env.seal(plain, cipher, key_bits))
        bare.xcrypt(nonce, plain)
    enc, dec, raw = [], [], []
    for _ in range(reps):
        t0 = time.perf_counter_ns()
        token = env.seal(plain, cipher, key_bits)
        t1 = time.perf_counter_ns()
        env.open(token)
        t2 = time.perf_counter_ns()
        bare.xcrypt(nonce, plain)
        t3 = time.perf_counter_ns()
        enc.append(t1 - t0)
        dec.append(t2 - t1)
        raw.append(t3 - t2)
    total = [e + d for e, d in zip(enc, dec)]
    us = lambda ns: "%.2f" % (ns / 1000)
    return [cipher, key_bits, size, reps,
            us(statistics.median(enc)), us(percentile(enc, 95)),
            us(statistics.median(dec)), us(percentile(dec, 95)),
            us(statistics.median(total)), us(statistics.median(raw))]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reps", type=int, default=1000)
    parser.add_argument("--warmup", type=int, default=50)
    parser.add_argument("--out", default="results/compute.csv")
    args = parser.parse_args()

    secret = os.urandom(32)
    env = Envelope(secret)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(HEADER)
        for cipher in CIPHER_NAMES:
            for key_bits in KEY_BITS_CHOICES:
                for size in SIZES:
                    row = measure(env, secret, cipher, key_bits, size, args.reps, args.warmup)
                    writer.writerow(row)
                    print("%-5s %d bits %3d B  enc %8s us  dec %8s us  total %8s us  cipher-only %8s us"
                          % (cipher, key_bits, size, row[4], row[6], row[8], row[9]), flush=True)
    print("wrote %s" % out)


if __name__ == "__main__":
    main()
