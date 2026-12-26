"""Never give a neutral centre a tint based on a neighbouring colour. Same measurement timing as phase."""
from pathlib import Path
import runpy
g=runpy.run_path(str(Path(__file__).with_name('third.py')))
emit,low,phase,light=[g[k] for k in ('emit','low','phase','light')]
pre="""
    vec3 pigment=.025*a-.03125*b+.40*(n-a)-.15*(x-m);
    pigment-=vec3(dot(pigment,vec3(1./3.)));
    vec3 tint=base-vec3(dot(base,vec3(1./3.)));
    float chrom=v4_abs(tint);
"""
def add(name,code,act=phase):
    emit(name,low+pre+code+act+light,14)
add('veil',"""
    float tintLimit=min(.35*chrom,1.5/255.);
    d+=(1.-k)*pigment*min(1.,tintLimit/max(v4_abs(pigment),1.e-7));
""")
add('ray',"""
    vec3 delta=d-vec3(dot(d,vec3(1./3.)));
    float scale=clamp(dot(delta+(1.-k)*pigment,tint)/max(dot(tint,tint),1.e-7),-.3,.3);
    d=d-delta+scale*tint;
""")
shield="""
    float tintLimit=min(.5*chrom,2./255.);
    d+=(1.-k)*pigment*min(1.,tintLimit/max(v4_abs(pigment),1.e-7));
"""
add('shield',shield)
# Same bound, less sensitivity to sub-code history fluctuations.
steady=phase.replace('.75/255.,6./255.', '1.5/255.,8./255.').replace('.75/255.,4./255.','1.5/255.,5./255.')
assert phase!=steady
add('quiet4',shield,steady)
