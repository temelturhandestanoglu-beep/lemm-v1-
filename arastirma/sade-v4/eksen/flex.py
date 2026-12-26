"""Balance per-pixel and within-tile differences equally. Test three temporal/colour limits."""
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
s=runpy.run_path(str(D/'model.py'))['s']
make,reduce_colour=s['create'],s['reduce_colour']
# Round the solution under equal weight for the level and the mean of the two gradients.
# Chroma and mean weights for X, A, B are [0,0,-2,-3,1,1] / 64.
eq='(-2.*a+b-vec3(dot(a,vec3(1./3.))))/64.'
make('equal',eq)
make('bound',eq,reduce_colour('min(.32,(.90/255.)/max(1.e-7,v4_abs(h)))'))
make('disagree',eq,reduce_colour('.42*smoothstep(.8/255.,4./255.,v4_abs((b-a)-vec3(dot(b-a,vec3(1./3.)))))'))
make('reserve',eq,reduce_colour('.32*(1.-smoothstep(8./255.,25./255.,spread))'))
