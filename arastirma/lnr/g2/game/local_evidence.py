"""Lossless, local-only comparison samples from one instrumented run."""
from pathlib import Path
import hashlib,json
import numpy as np
from .proof import rows,load

def film(root):
    from PIL import Image
    subset=[r for r in rows(root) if r['play']==r['applied']==1 and (root/(str(int(r['frame']))+'X.rgba')).exists()]
    if not subset:raise ValueError('No trace')
    output=root/'local-compare'
    output.mkdir(exist_ok=False)
    selected=[];frames=[];prev=-1
    for r in subset:
        if r['tick']<=prev:continue
        if frames and r['frame']>selected[-1]['frame']+4:break
        prev=int(r['tick'])
        a,b=(load(root,r,k) for k in 'XY')
        w,h=int(r['w']),int(r['h'])
        crop=(w//4,h//4,3*w//4,3*h//4)
        if not frames:
            for img,name in ((a,'X'),(b,'Y')):
                Image.fromarray(img).crop(crop).save(output/(name+'.png'))
        frames.append(Image.fromarray(np.hstack([a,b])))
        selected.append(dict(tick=prev,frame=int(r['frame']),seconds=float(r['end'])))
    if len(frames)<2:raise ValueError('No distinct motion')
    frames[0].save(output/'XY.png',save_all=True,append_images=frames[1:],duration=125,loop=0)
    result=dict(order=['X','Y'],replay_ms=125,frames=selected,
                files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in output.glob('*.png')})
    (output/'frames.json').write_text(json.dumps(result,indent=2))
    return result
