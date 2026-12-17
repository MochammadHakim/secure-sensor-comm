"""Pure functions for the sensor formulas and the M03 decision rule (from the assignment)."""

import random

ADC_MAX = 128
K_DEFAULT = 0.5
TD_LIMIT = 5.0

# Command string from M01 -> change of k applied by M02.
COMMANDS = {"DEC01": -0.1, "DEC02": -0.2, "INC01": 0.1, "INC02": 0.2}


def temp_m01(rng=random):
    """M01: T = rand * 5 + 40, rand uniform in [-1, 1]."""
    return rng.uniform(-1.0, 1.0) * 5 + 40


def temp_m02(k, adc):
    """M02: T = k * ADCval + 5."""
    return k * adc + 5


def random_adc(rng=random):
    """ADCval integer in 0..128 (both ends included)."""
    return rng.randint(0, ADC_MAX)


def apply_command(k, cmd):
    """Return the new k for `cmd`, or None if `cmd` is not a known command."""
    delta = COMMANDS.get(cmd)
    if delta is None:
        return None
    return round(k + delta, 2)


def combine(t1, t2):
    """M03 rule. Returns (td, tf, error).

    |Td| >= 5 is an error with Tf = 0. The assignment leaves |Td| == 5
    undefined; it is treated as an error (see docs/assumptions.md).
    """
    td = t1 - t2
    if abs(td) >= TD_LIMIT:
        return td, 0.0, True
    return td, (t1 + t2) / 2, False
