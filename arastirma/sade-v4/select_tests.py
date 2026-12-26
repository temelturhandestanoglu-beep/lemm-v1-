"""Resolve only the research fixtures affected by a change."""
import sys
import json

GROUPS={
    "lab":set(),
    "one":{"lab"},
    "flash":{"lab"},
    "check":{"flash"},
    "input":{"check"},
    "area":{"input"},
    "confirm":{"area"},
    "tone":{"check"},
    "pulse":{"tone"},
}
def jobs(paths):
    chosen=set()
    for path in paths:
        if path in ['.github/workflows/sade-v4.yml','arastirma/sade-v4/select_tests.py','arastirma/sade-v4/v3.sha256']:
            return sorted(GROUPS)
        if path.startswith('arastirma/sade-v4/'):
            sub=path.split('/')[2]
            if sub in GROUPS:chosen.add(sub)
    while True:
        larger=chosen|{k for k,v in GROUPS.items() if v & chosen}
        if chosen==larger:return sorted(chosen or GROUPS)
        chosen=larger
if __name__=='__main__':print(json.dumps(jobs(sys.stdin.read().splitlines())))
