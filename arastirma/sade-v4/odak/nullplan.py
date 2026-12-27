"""Preselected dimensions of the low-sensitivity subspace. CPU and shader share weights."""
from pathlib import Path
import json
D=Path(__file__).resolve().parent
dims={'basalt':20,'lumen':24,'helium':28,'horizon':32}
trials=json.loads((D/'evidence/sensitivity.json').read_text())['modes']['mixed']['fits']
groups={n:('free',j)for n,j in dims.items()}
plans={n:trials[str(k)][-1]for n,k in dims.items()}
# P can change the channel mean but no chromatic coefficient may depend on P.
T_INDICES=(1,2,3,4,5,7,9,11,13,15,17,21)
for n,row in plans.items():
    assert row['passed'] and len(row['weights'])==44
    for i in T_INDICES:
        assert row['weights'][2*i]==0.
        if n=='basalt':assert row['weights'][2*i+1]==0.
