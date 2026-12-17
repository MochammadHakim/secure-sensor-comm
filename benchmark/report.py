"""Summarize the benchmark CSVs.

Reads results/compute.csv and results/transmission.csv, writes results/summary.csv,
prints Markdown tables and, if matplotlib is installed, writes two charts (PNG).
Total delay = median transmission delay + median compute delay (seal + open).

    python -m benchmark.report
"""

import argparse
import csv
import statistics
from collections import defaultdict
from pathlib import Path

from benchmark.bench_compute import percentile

SUMMARY_HEADER = ["channel", "cipher", "key_bits", "size", "n", "tx_median_us", "tx_p95_us",
                  "wire_bytes", "compute_total_median_us", "total_median_us"]


def read_csv(path):
    with Path(path).open(newline="") as fh:
        return list(csv.DictReader(fh))


def summarize(compute_rows, tx_rows):
    compute = {(r["cipher"], int(r["key_bits"]), int(r["size"])): float(r["total_median_us"])
               for r in compute_rows}
    groups = defaultdict(list)
    wire = {}
    for r in tx_rows:
        key = (r["channel"], r["cipher"], int(r["key_bits"]), int(r["size"]))
        groups[key].append(float(r["delay_us"]))
        wire[key] = int(r["wire_bytes"])
    rows = []
    for key in sorted(groups):
        channel, cipher, key_bits, size = key
        delays = groups[key]
        comp = compute.get((cipher, key_bits, size), float("nan"))
        median = statistics.median(delays)
        rows.append([channel, cipher, key_bits, size, len(delays), "%.2f" % median,
                     "%.2f" % percentile(delays, 95), wire[key], "%.2f" % comp, "%.2f" % (median + comp)])
    return rows


def markdown(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def charts(compute_rows, summary_rows, outdir):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed: skipping charts (pip install -r requirements-dev.txt)")
        return

    if not compute_rows or not summary_rows:
        print("no benchmark rows: skipping charts")
        return

    panels = [(col, title) for col, title in (("total_median_us", "Computational delay: seal + open"),
                                              ("cipher_median_us", "Bare cipher pass (no HMAC/base64)"))
              if compute_rows and col in compute_rows[0]]
    fig, axes = plt.subplots(1, len(panels), figsize=(6 * len(panels), 4), squeeze=False)
    for ax, (col, title) in zip(axes[0], panels):
        series = defaultdict(list)
        for r in compute_rows:
            series[(r["cipher"], r["key_bits"])].append((int(r["size"]), float(r[col])))
        for (cipher, bits), pts in sorted(series.items()):
            ax.plot(*zip(*sorted(pts)), marker="o", label="%s-%s" % (cipher.upper(), bits))
        ax.set(xlabel="message size (bytes)", ylabel="median (us)", yscale="log", title=title)
        ax.legend()
    fig.tight_layout()
    fig.savefig(outdir / "compute.png", dpi=150)

    channels = sorted({r[0] for r in summary_rows})
    fig, axes = plt.subplots(1, len(channels), figsize=(6 * len(channels), 4), squeeze=False)
    for ax, channel in zip(axes[0], channels):
        series = defaultdict(list)
        for r in summary_rows:
            if r[0] == channel:
                series[(r[1], r[2])].append((r[3], float(r[5])))
        for (cipher, bits), pts in sorted(series.items()):
            ax.plot(*zip(*sorted(pts)), marker="o", label="%s-%s" % (cipher.upper(), bits))
        ax.set(xlabel="message size (bytes)", ylabel="median delay (us)",
               title="Transmission delay (%s)" % channel.upper())
        ax.set_ylim(bottom=0)  # do not zoom into noise-level differences
        ax.legend()
    fig.tight_layout()
    fig.savefig(outdir / "transmission.png", dpi=150)
    print("wrote %s and %s" % (outdir / "compute.png", outdir / "transmission.png"))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", default="results")
    args = parser.parse_args()
    outdir = Path(args.dir)

    compute_rows = read_csv(outdir / "compute.csv")
    tx_rows = read_csv(outdir / "transmission.csv")
    rows = summarize(compute_rows, tx_rows)
    with (outdir / "summary.csv").open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(SUMMARY_HEADER)
        writer.writerows(rows)

    print("## Computational delay (us)\n")
    print(markdown(["cipher", "key_bits", "size", "enc_median", "dec_median", "total_median", "cipher_only_median"],
                   [[r["cipher"], r["key_bits"], r["size"], r["enc_median_us"], r["dec_median_us"],
                     r["total_median_us"], r.get("cipher_median_us", "-")] for r in compute_rows]))
    print("\n## Transmission and total delay (us)\n")
    print(markdown(SUMMARY_HEADER, rows))
    print("\nwrote %s" % (outdir / "summary.csv"))
    charts(compute_rows, rows, outdir)


if __name__ == "__main__":
    main()
