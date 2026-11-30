#!/usr/bin/env python3
"""Exercise the production Context, confidence gate and final public guide export on a modeled queue."""
from test_present_guide_safety import main

CASES = ('b1-race','b1-cut-race','b1-snapshot-observation','b1-steady', 'b1-cut', 'b1-stale', 'b1-source-resize', 'b1-fallback',
         'b1-legacy', 'b1-pending', 'b1-timeline', 'b1-queue', 'b1-post-reader', 'b1-counters', 'b1-cut-warmup', 'b1-cut-budget', 'b1-cut-late')

if __name__ == '__main__':
    raise SystemExit(main(CASES))
