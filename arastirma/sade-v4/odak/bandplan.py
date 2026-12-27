"""Fixed after the 96 training regions, before replay or independent examination."""
import json
from pathlib import Path
D=Path(__file__).resolve().parent
trials=json.loads((D/'evidence/bandfit.json').read_text())['trials']
groups={'sector':('free','design'),'canal':('free','buffer'),
        'ellipse':('hue','design'),'quartz':('common','buffer')}
plans={n:trials[k][mode][-1]for n,(k,mode)in groups.items()}
assert all(r['passed'] for r in plans.values())
