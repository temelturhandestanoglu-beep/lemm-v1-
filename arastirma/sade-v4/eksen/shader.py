"""Factorial ablation of the two spatial inputs under the same Glide temporal rule."""
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
lib=runpy.run_path(str(D.parent/'omuz/combined.py'))
temporal,move,limited=[lib[k] for k in ('temporal','move','limited')]
for name,drop in [('onlya','mx=vec3(0.);'),('onlyx','na=vec3(0.);'),('neither','mx=vec3(0.);na=vec3(0.);')]:
    phrase='    vec3 detail='
    assert limited.count(phrase)==1
    temporal(name,move,limited.replace(phrase,'    '+drop+'\n'+phrase))
