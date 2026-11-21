#!/usr/bin/env python3
"""Lossless R9 evidence in GitHub job log; do not trust artifact upload quota."""
import importlib.util
from pathlib import Path
base=Path(__file__).resolve().parents[1]/"lifecycle-churn"/"emit_evidence.py"
spec=importlib.util.spec_from_file_location("r7_emit",base)
r7=importlib.util.module_from_spec(spec)
spec.loader.exec_module(r7)
r7.FILES=r7.FILES+("bad-interior.exit","bad-interior.json","bad-interior.stderr.log")
if __name__=="__main__":r7.main()
