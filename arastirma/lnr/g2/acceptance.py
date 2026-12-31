"""Negative tests in isolated game copies and evidence for rejecting unprocessed frames."""
from pathlib import Path
import json,tempfile,struct
import game_deps as g
import installer,trials
import numpy as np
from game.proof import load,rows,sha

def controls():
    installer.prepare(offline=True)
    template=(installer.LIVE/'fast.g2').read_bytes()
    damaged=bytearray(template);damaged[-2]^=4
    wrong=bytearray(template);wrong[4]=9
    zeros=b'\0'*(41*4)
    h=2166136261
    for b in zeros:h=((h^b)*16777619)&0xffffffff
    forms={'missing':None,'damaged':damaged,'unknown':wrong,'zero':template[:16]+struct.pack('<I',h)+zeros}
    path=Path(tempfile.mkdtemp(dir=g.WORK,prefix='controls-'))
    results={}
    with installer.locked(False),g.display(g.env(g.ROOT,path/'server'),path/'xvfb',800,600) as display:
        for mode,value in forms.items():
            model=path/(mode+'.g2')
            if value is not None:model.write_bytes(value)
            root=path/mode
            perf=trials.run(installer.LIVE/'neverball-g2',model,root,route=3,size=(321,181),seconds=3,
                            minimum=72,key='F1',private_display=display)
            r=rows(root)
            selected=[a for a in r if (root/f"{int(a['frame'])}X.rgba").exists()]
            peak,post=0,0
            for a in selected:
                x,y,z,p=[load(root,a,k) for k in 'XYZP']
                peak=max(peak,int(abs(x.astype('i')-y).max()));post=max(post,int(abs(z.astype('i')-p).max()))
            reason=next((line for line in (root/'run.log').read_text().splitlines() if line.startswith('G2 error')),None)
            expected=(bool(perf['counts']['on']) and perf['errors']==0) if mode=='zero' else (
                perf['errors']==1 and perf['counts']['on']==0 and reason and not np.any(r['on']))
            if not selected or peak!=0 or post!=0 or not expected:raise ValueError((mode,reason,peak,post,expected))
            results[mode]=dict(sha=perf['run']['model'],captures=len(selected),original_max=peak,present_max=post,
                               reason=reason,counts=perf['counts'],tick=perf['tick'],size=perf['resolution'])
    (path/'summary.json').write_text(json.dumps(results,indent=2))
    return path
if __name__=='__main__':print(controls().name)
