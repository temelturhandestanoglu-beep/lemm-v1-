"""Conditional separation of bright and dark response, using only current shader registers."""
from pathlib import Path
import runpy
g=runpy.run_path(str(Path(__file__).with_name("stable.py")))
emit,regular,local,make,texture=[g[k] for k in ("emit","regular","local","make","texture")]
blend="""
    vec3 amp=abs(sa);
    float aWeight=smoothstep(2./255.,3.5/255.,min(amp.r,min(amp.g,amp.b)));
"""
high="mix(.1875*sa+.375*sb-.125*da+.875*db,1.25*sa-.75*sb+.875*da+.25*db,aWeight)"
emit("soft",texture+blend+make(high))
emit("shade",regular+local+blend+make(high))
# Turn off dark correction in weak textures. 'restRange' drops the largest of four displacements.
gated=texture.replace('smoothstep(.02/255.,.30/255.,restRange)','smoothstep(3.001/255.,11./255.,restRange)')
assert gated!=texture
emit("slope",gated+blend+make(high))
