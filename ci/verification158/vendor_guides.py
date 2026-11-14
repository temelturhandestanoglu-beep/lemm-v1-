"""Replace one class of guides in a pinned vendor fixture and compare the true readback."""
import argparse
import json
from pathlib import Path
import shutil
import struct
import numpy as np

p=argparse.ArgumentParser()
p.add_argument('action',choices=['prepare','score'])
p.add_argument('variant',choices=['original','identity','unset','zero-flow','reverse-flow','half-flow','pixel-order'])
p.add_argument('--out', type=Path)
a=p.parse_args()
base=Path('inputs/timing-1080p')
target=Path('inputs/guide-test')
if a.action=='prepare':
    shutil.copytree(base,target,dirs_exist_ok=True)
    if a.variant in ('identity','unset'):
        matrix=(np.eye(4) if a.variant=='identity' else np.full((4,4),np.finfo(np.float32).max)).astype('<f4').tobytes()
        for name in ('frame.bin','frame0.bin'):
            path=target/name
            b=bytearray(path.read_bytes())
            assert len(b)==204 and struct.unpack_from('<4I',b,36)==(1920,1080,1920,1080)
            b[76:140]=matrix;b[140:204]=matrix;path.write_bytes(b)
    if a.variant in ('zero-flow','reverse-flow','half-flow','pixel-order'):
        for name in ('motion0.bin','motion10.bin'):
            path=target/name
            flow=np.fromfile(path,dtype='<f2').reshape(1080,1920,2)
            if a.variant=='pixel-order': flow=flow[:,:,::-1].copy()
            else: flow*=dict(zip(('zero-flow','reverse-flow','half-flow'),(0,-1,.5)))[a.variant]
            flow.tofile(path)
else:
    def load(path):
        return np.fromfile(path,np.uint8).reshape(1080,1920,4)[:,:,:3].astype(np.float64)
    raw=load(a.out);ref=load('references/timing-1080p-t0.5.bin')
    motion=np.fromfile(base/'motion10.bin',dtype='<f2').reshape(1080,1920,2).astype(float)*[1920,1080]
    magnitude=np.linalg.norm(motion,axis=2)
    diff=raw-ref
    mae=np.abs(diff).mean(axis=2)
    mask=magnitude>np.nanpercentile(magnitude,90)
    psnr=10*np.log10(255**2/(diff**2).mean()) if np.any(diff) else None
    print(json.dumps(dict(guide=a.variant,reference_psnr_rgb=psnr,reference_mae_rgb=float(mae.mean()),high_motion_pixels=int(mask.sum()),high_motion_mae=float(mae[mask].mean()) if mask.any() else None)))
