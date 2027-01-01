#!/usr/bin/env python3
"""Compatibility wrapper: the old v1 `run_eval.py` is honestly named `smoke_compiler.py`.

It is a SCRIPTED_FIXTURE / COMPILER_SMOKE compiler regression suite, not an LLM eval.
"""
import runpy
import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parent / "smoke_compiler.py"

if __name__ == "__main__":
    print("note: evals/run_eval.py is a wrapper for evals/smoke_compiler.py (SCRIPTED_FIXTURE)")
    sys.argv[0] = str(TARGET)
    runpy.run_path(str(TARGET), run_name="__main__")
