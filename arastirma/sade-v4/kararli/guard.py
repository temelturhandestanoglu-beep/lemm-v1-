"""Limit the change between the two bright responses before applying the varying weight."""
from pathlib import Path
import runpy
g=runpy.run_path(str(Path(__file__).with_name("soft.py")))
emit,regular,make,texture,blend=[g[k] for k in ("emit","regular","make","texture","blend")]
protect=blend+"""
    vec3 baseLight=.1875*sa+.375*sb-.125*da+.875*db;
    vec3 strongLight=1.25*sa-.75*sb+.875*da+.25*db;
    vec3 swing=clamp(strongLight-baseLight,vec3(-1.5/255.),vec3(1.5/255.));
"""
bright=make("baseLight+aWeight*swing")
emit("guard",texture+protect+bright)
# Same bright response, with the dark formula of Pulse. The extra detail is only for lost support.
light=g["g"]["g"]
extra=bright.replace("    float k2", "    vec3 freshHP=pc.slot==0u?n-a:m-b;\n    float k2")
extra=extra.replace("mix(dark,bright,k),","mix(dark,bright,k)+l_missing*h*1.25*freshHP,")
assert extra.count("freshHP")==2
emit("plain",regular+light['uniform']+protect+extra)
# Require centre colour evidence as well as structure before the dark correction can open.
limited=texture.replace("vec3 dark=textureWeight", "vec3 dark=smoothstep(3.001/255.,5./255.,spread)*textureWeight")
assert limited!=texture
emit("fence",limited+protect+bright)
