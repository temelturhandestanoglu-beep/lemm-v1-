"""Metadata-only coverage of three public UE samples. No executable inputs.
No download during unit tests. No resources are passed into D3D or the planner.
"""
from hashlib import sha256
import json
from pathlib import Path
from struct import Struct
import sys
from urllib.request import HTTPRedirectHandler, build_opener
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ue_index

PINS={
    'rogue': (112252, '4b26787f619839c901b9e1b6602ad3d91e5dccb42b435048a0254a72ae3e9be1',
        'tomlooman/ActionRoguelike/d554f7e2ddf4d30869a517ef3079f5dbc81a15d7/'
        'CollectedPSOs/++UE5+Release-5.3-CL-28051148-ActionRoguelike_PCD3D_SM6_1637F1CB4A3E19BF019B4C9BD5A821B6.rec.upipelinecache'),
    'gameshk': (92712, '8f18707fe81720a7f25624702a41fae625d3784cefc72742bcde08dc9d5b3f14',
        'tomlooman/ActionRoguelike/d554f7e2ddf4d30869a517ef3079f5dbc81a15d7/'
        'CollectedPSOs/ShaderStableInfo-ActionRoguelike-PCD3D_SM6.shk'),
    'globalshk': (208023, '23ecb30a7fdb0704f624c9244d80e95e28e01d4e20eaba5b082773c60bd31f28',
        'tomlooman/ActionRoguelike/d554f7e2ddf4d30869a517ef3079f5dbc81a15d7/'
        'CollectedPSOs/ShaderStableInfo-Global-PCD3D_SM6.shk'),
    'com': (2364436, '8eb00f53ae3f3c5368ca15475496bf8d36720ae0474ae3bedd49c4ac224f88f9',
        'oGhostHaze/Commandos/8fe398a84e85f6b8baad9e65b72cd3ec0869626d/'
        'Saved/Commandos_PCD3D_SM5.upipelinecache'),
    'weird': (174963, '4a3662779bd7105bf403804fc8645c76f214079ebe6eb9507cbf0e9be5d9fce0',
        'ethanfischer/weirdplace2/ef5adebd4e7947551b9db32b9782e0df18c96ad5/'
        'Content/PipelineCaches/Windows/weirdplace2_PCD3D_SM6.stable.upipelinecache'),
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def verified(key,blob):
    n,digest,_=PINS[key]
    if len(blob)!=n or sha256(blob).hexdigest()!=digest:
        raise ValueError('unexpected sample '+key)
    return blob


def stable_ids(blob):
    """Observed v1 identity table only. The variable stable-key tail stays opaque."""
    header=Struct('<8sIQI')
    if not header.size<len(blob)<=8<<20:
        raise ValueError('invalid table size')
    magic,ver,records,n=header.unpack_from(blob)
    stop=header.size+20*n
    if (magic!=b'STBLSHDR' or ver!=1 or not 0<records<=1<<20 or
            not 2<=n<=131072 or stop>=len(blob)):
        raise ValueError('unsupported identity table')
    hashes={blob[k:k+20] for k in range(header.size,stop,20)}
    if len(hashes)!=n or bytes(20) not in hashes:
        raise ValueError('unexpected hash set')
    hashes.remove(bytes(20))
    return hashes


def coverage(seq,budget,cutoff):
    # Compare retrospective ordering on ONE capture. Binding totals are
    # hindsight as well. Neither metric predicts another playthrough.
    def count(items):
        return sum(f is not None and f<=cutoff for f,b in items)
    if not any(f is not None for f,b in seq):
        return None
    return dict(file_order=count(seq[:budget]),
                frequent=count(sorted(seq,key=lambda p:-p[1])[:budget]),
                first_upper_bound=min(budget,count(seq)))


def profile(blob,metadata=None):
    if len(blob)>8<<20:
        raise ValueError('cache too large')
    rows=[]
    stats=ue_index._parse(blob,audit=rows)
    by_kind=stats['descriptors']
    seq=[(f,b) for f,b,ids in rows]
    all_ids={k for f,b,ids in rows for k in ids}
    result=dict(version=stats['version'],rows=len(rows),graphics=by_kind['graphics'],
                compute=by_kind['compute'],unique_refs=len(all_ids),
                first_known=sum(f is not None for f,b in seq),first0=sum(f==0 for f,b in seq),
                first60=sum(f is not None and f<=60 for f,b in seq),
                by_1800=sum(f is not None and f<=1800 for f,b in seq),
                binds_positive=sum(b>0 for f,b in seq),preparable=0,metadata_matches=None)
    if metadata is not None:
        result['metadata_matches']=sum(ids<=metadata for f,b,ids in rows)
        result['metadata_ids']=len(all_ids & metadata)
    result['ordering_60']={n:coverage(seq,n,60) for n in (32,128,256,332)}
    return result


def run(path):
    def read(k):
        size,sha,link=PINS[k]
        if path=='--pinned-public':
            with build_opener(NoRedirect()).open('https://raw.githubusercontent.com/'+link,timeout=25) as r:
                blob=r.read(size+1)
        else:
            with (Path(path)/(k+'.bin')).open('rb') as f:
                blob=f.read(size+1)
        verified(k,blob)
        print(f'PUBLIC source={k} bytes={size} sha256={sha}')
        return blob

    game,common=stable_ids(read('gameshk')),stable_ids(read('globalshk'))
    for key in ('com','weird','rogue'):
        data=read(key)
        result=profile(data,game|common if key=='rogue' else None)
        if key=='rogue':
            result['game_only']=profile(data,game)['metadata_matches']
            result['global_only']=profile(data,common)['metadata_matches']
        print('PUBLIC '+key+' '+json.dumps(result,sort_keys=True))
    print('PUBLIC PASS samples=3 metadata=2 bytecode=0 game=0')


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('Provide an offline sample directory or --pinned-public')
    run(sys.argv[1])
