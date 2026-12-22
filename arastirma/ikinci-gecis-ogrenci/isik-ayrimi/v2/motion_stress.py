"""Development only. Same 40..47 cases as lab/stress.py and lab/flow_gap.py."""
import csv
import sys
from itertools import chain
import cv2
import numpy as np

from stress import _cases, _counts, _row
from flow_gap import slow
from holdout import KEYS
from motion import robust


def main():
    cv2.setNumThreads(1)
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['case','scene','pixels','positive','tp','fp','light','light_fp',
                  'precision','recall','fpr','light_fpr'])
    sums = {}
    for k in KEYS:
        for name, x, mv, labels in chain(_cases(k), (slow(k, i) for i in (1, 2, 3, 4))):
            hit, filtered = robust(x, mv)
            assert hit.shape == x.shape[:3] and hit.dtype == np.bool_
            assert filtered.dtype == np.float32 and filtered.shape == mv.shape
            counts = _counts(hit[3:], labels)
            sums.setdefault(name, np.zeros(6, 'i8'))[:] += counts
            out.writerow(_row(name, k, counts))
    for name, counts in sums.items():
        out.writerow(_row(name, 'all', counts))


if __name__ == '__main__':
    main()
