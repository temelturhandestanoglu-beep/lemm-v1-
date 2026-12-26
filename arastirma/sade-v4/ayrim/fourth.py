"""The bright neighbour can change the gain even if its colour never enters the centre."""
from pathlib import Path
import runpy
g=runpy.run_path(str(Path(__file__).with_name('third.py')))
emit,shield,change,light=[g[k] for k in ('emit','shield','change','light')]
pulse=g['g']['pulse']
# Only the dark end changes. Soft curve suppresses the gain swing at a silhouette.
soft="""
    float daylight=smoothstep(28./255.,64./255.,dot(x,vec3(.25,.50,.25)));
    ridge=mix(1.,ridge,daylight);
"""
centre="""
    float support=(1.-smoothstep(3./255.,13./255.,v4_abs(m-x)))*(1.-smoothstep(1./255.,6./255.,v4_abs(n-a)));
    float omit=1.-support;
"""
clean=centre+g['aa']+g['xx']
emit('even',soft+pulse+light,14)
emit('local',clean+shield+light,14)
# Limit dark-edge gain variation without tying the correction to newly exposed age.
emit('round',soft+pulse+'    d*=mix(.5,1.,daylight);\n'+light,14)
# A small disagreement shared by both slots often outlives the light pulse.
# Smoothly reduce only the history reaction for such a pair.
calm=change.replace('h*disagree*(1.-age)','h*disagree*(1.-age)*smoothstep(1.5/255.,6./255.,v4_abs(a-b))')
assert calm!=change
emit('calm9',clean+shield+calm+light,14)
