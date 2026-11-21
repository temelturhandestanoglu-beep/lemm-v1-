#!/usr/bin/env python3
"""R12 lossless native evidence export; mandatory negative native process records."""
import importlib.util
from pathlib import Path
base=Path(__file__).resolve().parents[1]/"lifecycle-churn"/"emit_evidence.py"
spec=importlib.util.spec_from_file_location("r7_emit_r12",base)
r7=importlib.util.module_from_spec(spec);spec.loader.exec_module(r7)
r7.FILES=r7.FILES+tuple(name+suffix for name in ("bad-age","bad-ghost")
                        for suffix in (".exit",".json",".stderr.log"))
if __name__=="__main__":r7.main()
