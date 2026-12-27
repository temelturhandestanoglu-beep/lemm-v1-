"""Generate production-size temporary shaders on top of the independent V4 route."""
from pathlib import Path
import runpy
D = Path(__file__).resolve().parent
prior = runpy.run_path(str(D.parent/'izlek/shader.py'))
body,emit,cut,edit = (prior[k] for k in ('body','emit','replace_block','edit'))
# Unused legacy helpers are removed by the compiler. No fetches inside the estimator.
centre = cut(body,'    float k=','    vec3 f=', '    float gap=v4_gap;\n')
centre = edit(centre,'    d*=ridge*pc.strength_delta;','    d*=pc.strength_delta;')
formula = """
    vec3 curve=min(a*a/max(x,vec3(6./255.)),.5*abs(a));
    vec3 miss=b-(a+curve);
    vec3 t=miss*(255./2.);
    vec3 weight=t*t/(1.+t*t);
    vec3 high=.625*b-.075*a-clamp(.625*(b-a),vec3(-1.5/255.),vec3(1.5/255.));
    vec3 d=mix(ESTIMATE,high,daylight);

"""
series = dict(solo='.3125*b-.0375*a-.875*weight*miss',
              union='.3125*b-.0375*a-.875*v4_abs(weight)*miss',
              secant='.275*a+.125*curve-.625*miss/(1.+abs(t))')
for name,expr in series.items():
    emit(name,cut(centre,'    ridge=mix','    vec3 shortF=',formula.replace('ESTIMATE',expr)))
