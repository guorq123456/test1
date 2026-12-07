"""PILOT_FAST: a pilot driver's two fits through analysis/scaling/fastgrads.py; its other steps are untouched.

    PILOT_FAST=numpy            the fits with the faster sums, same interpreter
    PILOT_FAST=torch            the fits with torch gradients (cuda when there is one)
    PILOT_FAST_PYTHON=PATH      the interpreter the fits run under (one that has torch and numpy); default: this one

Unset (the default), every command is what it was. A net fitted this way says so in its info ("fastgrads"); it is
not bitwise the net the plain fit gives (analysis/scaling/fastgrads.py), so it is gated like any new net.
"""
import os
import sys

FAST = os.environ.get("PILOT_FAST", "")
PYTHON = os.environ.get("PILOT_FAST_PYTHON") or sys.executable


def command(args):
    """[interpreter, ...] for a driver's step `args`."""
    args = list(args)
    if FAST not in ("", "numpy", "torch"):
        raise SystemExit("PILOT_FAST: numpy or torch")
    if FAST and args[0] == "analysis/scaling/train_mid.py":
        return [PYTHON, "analysis/scaling/fastgrads.py", "--backend", FAST, "script"] + args
    if FAST and args[:3] == ["-m", "svsim.learn.setpolicy", "fit"]:
        return [PYTHON, "analysis/scaling/fastgrads.py", "--backend", FAST, "module"] + args[1:]
    return [sys.executable] + args
