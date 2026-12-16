"""Read-only comparison, never a PSO selector. Use pinned cooked_lab fixtures only.

Map prefixes model sparse and dense requests, not observed gameplay. Timed
sections include hashing and parsing all tables, not I/O or codec setup.
"""
from hashlib import sha256
from itertools import islice
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns

sys.path.insert(0,str(Path(__file__).resolve().parent))
import cooked
import cooked_lab
import release_bind as rb
from ue_inputs import FORMATS, require


def subset(data,meta,decode,count):
    ids,layout=rb.index(data,meta)
    require(type(count) is int and 0<count<=len(layout['maps']),'map-count')
    keys=tuple(ids)
    wanted={}
    for start,n,_,_ in islice(FORMATS[2].iter_unpack(layout['spans']),count):
        for (slot,) in FORMATS[5].iter_unpack(layout['indices'][start*4:(start+n)*4]):
            key=keys[slot]
            wanted[key]=ids[key]
    selected=rb.select(data,ids,layout,wanted,decode)
    return {k:(f,sha256(b).digest()) for k,f,b in rb.programs(data,selected,decode)}


def measure(folder,decode,name):
    paths=(name+'/archive.bin',name+'/meta.json')
    blobs=tuple(cooked_lab.verified(folder,cooked_lab.SAMPLES,k) for k in paths)
    def timed(count):
        # Reject changed bytes before native calls, even with warm input data.
        start=process_time_ns()
        for path,data in zip(paths,blobs):
            require(sha256(data).hexdigest()==cooked_lab.SAMPLES[path][1],'changed input')
        if count:
            result=subset(*blobs,decode,count)
        else:
            result=cooked.inspect(*blobs,decode)[1]
        return result,process_time_ns()-start
    stats,all_ids=cooked.inspect(*blobs,decode)
    n=stats['maps']
    options=(0,(n+7)//8,(n+1)//2,n)
    times={count:[] for count in options}
    sizes={}
    # Counterbalance order across eight trials, no adaptive choice of maps.
    for j in range(8):
        order=options[j%4:]+options[:j%4]
        for count in (order if j<4 else order[::-1]):
            actual,elapsed=timed(count)
            require(all_ids.items()>=actual.items() and actual,'digest or stage mismatch')
            if count in (0,n):
                require(all_ids==actual,'incomplete output')
            times[count].append(elapsed)
            sizes[count]=len(actual)
    print(f'SELECT {name} maps={n} programs={len(all_ids)}')
    for count in options:
        print(f'SELECT_CPU count={count or "full"} programs={sizes[count]} '
              f'median_ms={median(times[count])/1e6:.3f} ns={",".join(map(str,times[count]))}')
    return [times[k] for k in options],[sizes[k] for k in options]


def main(root):
    with TemporaryDirectory() as work:
        decode=cooked_lab.decoder(root,Path(work))
        results=[measure(root,decode,key) for key in ('plunder','sm5','genome','genome5')]
    for i,tag in enumerate(('baseline','one_eighth','half','all')):
        totals=[sum(t[i][j] for t,n in results) for j in range(8)]
        print(f'SELECT_TOTAL mode={tag} programs={sum(n[i] for t,n in results)} '
              f'median_ms={median(totals)/1e6:.3f} trials={len(totals)}')
    print('SELECT PASS stage_and_digest=equal compiler_calls=0 driver_calls=0')


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('Expected directory of pinned cooked_lab fixtures')
    main(Path(sys.argv[1]))
