"""Recompute the frozen paired blind scores from RGB8 in the portable archive, with no executable."""
import json
from pathlib import Path
import csv,sys
import phaseveilscore as s

D=Path(__file__).resolve().parent
PIN='b4a2f8bbc2b08e92f81fc7adf534f1de0c48e7097ee2ac823e27c545952004a3'


def replay(root):
    src=D/'evidence/phaseveil25_score.json'
    s.require(s.R.digest(src)==PIN,'invalid scores')
    doc=s.R.read(src)
    scene=s.R.read(s.P.RECORD)
    names=doc['names']
    result=[]
    for net,pin in doc['files'].items():
        path=root/(net+'.bin')
        s.require(s.R.digest(path)==pin['trace'],'incorrect RGB8 hash')
        for case,block in s.P.blocks(path,names):
            tag=net+'/'+case
            xyz,masks=s.alignment(case,scene['cases'][case])
            raw=dict(zip(names,block,strict=True))
            record=s.analyse(xyz,raw,masks)
            saved=doc['records'][tag]
            s.require(set(record)==set(saved)-{'host_rows'},'unexpected scores')
            for key,val in record.items():
                s.require(json.loads(json.dumps(val,allow_nan=False))==saved[key],tag+'/'+key)
            for name in names:
                v=record['means'][name]
                q=record['regressions'][name]['new']
                result.append([tag,name,len(xyz),v['mae'],v['temporal'],v['chroma'],q['scene_colour'],q['halo']])
    s.require(len(result)==84,'incomplete')
    return result


if __name__=='__main__':
    results=replay(Path(sys.argv[1]) if len(sys.argv)>1 else D/'samples')
    out=csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(['case','method','centres','mae','temporal','chroma','new_colour_steps','halo_proxy'])
    out.writerows(results)
