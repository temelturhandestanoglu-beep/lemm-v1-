"""Measure guide transactions for exact run-time sharing, including mixed-cell reads.

Pass each guide through the codec before allowing the next lookup. This counts
logical accesses, not DRAM bytes, cache lines, group traffic, time or FPS.
"""
from pathlib import Path
import json
import sys
import hashlib
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import require, simulate, scenes, exact


class Storage:
    def __init__(self, k):
        self.k = k
        self.extra = self.writes = self.lookups = 0

    def read(self, active, y, x):
        # Every lookup first reads the origin of its cell. Only mixed cells
        # need a second read, and only when the coordinate isn't the origin.
        extra = ((y % self.k != 0) | (x % self.k != 0)) & ~self.same[y,x]
        self.extra += int(np.count_nonzero(active & extra))
        self.lookups += int(np.count_nonzero(active))

    def write(self, bits, flow):
        k = self.k
        h,w = bits.shape
        packed = np.stack((bits, np.ascontiguousarray(flow).view('<u4').reshape(h,w)),axis=-1)
        require(np.all((bits >> 31) == 0),'unexpected depth sign')
        mask = np.uint32(1<<31)
        cells = np.pad(packed, ((0,-h%k),(0,-w%k),(0,0)))
        cells = cells.reshape(cells.shape[0]//k,k,-1,k,2)
        valid = (np.arange(cells.shape[0])[:,None]+1)*k<=h
        full = valid & ((np.arange(cells.shape[2])[None,:]+1)*k<=w)
        same = full & np.all(cells==cells[:,:1,:,:1],axis=(1,3,4))
        self.writes += h*w-int(same.sum())*(k*k-1)
        # Poison unused addresses to catch an accidental read.
        enc = np.where(same[:,None,:,None,None],np.uint32(0xdeadbeef),cells)
        enc[:,0,:,0]=cells[:,0,:,0]
        enc[:,0,:,0,0] |= np.where(same,mask,np.uint32(0))
        head = enc[:,:1,:,:1].copy()
        flag = (head[...,0] & mask)!=0
        head[...,0] &= ~mask
        decoded = np.where(flag[...,None],head,enc)
        self.same = np.broadcast_to(flag,cells.shape[:-1]).reshape(cells.shape[0]*k,-1)[:h,:w]
        out = decoded.reshape(cells.shape[0]*k,-1,2)[:h,:w]
        require(np.array_equal(out,packed),'storage round-trip mismatch')
        return out[...,0].copy(),out[...,1].copy().view('<f2').reshape(h,w,2)


def count(sequence):
    normal={}
    results = {k:dict(writes=0,extra=0,lookups=0,changed=0) for k in (2,4)}
    pixels=0
    for name,frames in sequence:
        ref=simulate(frames,1,normal)
        pixels += ref[...,0].size
        for k,row in results.items():
            trace=Storage(k)
            out=simulate(frames,1,trace=trace)
            require(np.array_equal(out.view('u2'),ref.view('u2')),f'{name} lossless mismatch')
            for key in ('extra','writes','lookups'):
                row[key]+=getattr(trace,key)
    base=8*(sum(normal.values())+3*pixels)
    for row in results.values():
        require(row['lookups']==normal['previous'],'missed previous loads')
        row['logical_bytes']=base+8*(row['extra']+row['writes']-pixels)
        row['saving_pct']=round(100*(1-row['logical_bytes']/base),4)
    return dict(full_bytes=base,pixels=pixels,variants=results)


def slope():
    # Smooth, sloped depth. No two adjacent pixels have identical depth bits.
    # Keep in the same (valid) range, even after inversion. No image target.
    for name,frames in scenes():
        for f in frames:
            z=f[5]
            z += np.linspace(0,.03,z.shape[1],dtype=np.float32)[None,:]
        yield name,frames


if __name__=='__main__':
    report = {'fixtures':count(scenes()), 'sloped':count(slope()),
              'exact_hlsl':{k:hashlib.sha256(exact(k).encode()).hexdigest() for k in (2,4)}}
    if len(sys.argv)>1:
        import silver
        report['standard_silver']=count(silver.scenes(Path(sys.argv[1])))
    print(json.dumps(report,indent=2))
