"""Group open variants before choosing a single oracle per family."""
import gzip,json
from collections import defaultdict
from statistics import mean
from pnet import HERE
def report():
    s=json.loads(gzip.decompress((HERE/'evidence/dev1.json.gz').read_bytes()))
    result={}
    for domain,rows in s['rows'].items():
        families=defaultdict(list)
        for key,row in rows.items():
            fam=key.rsplit('-',1)[0] if domain!='field' else key
            families[fam].append(row)
        o={}
        for fam,values in families.items():
            stats={k:mean(v['oracle'][k] for v in values) for k in ('frame','frame_grid','pixel','pixel_grid')}
            choices={k:mean(v['states'][k]['groups']['all']['err'] for v in values) for k in ('r42','r50','r52','p01','p05','p06')}
            stats['family']=min(choices[k] for k in ('r42','r50','r52'))
            o[fam]=dict(stats,**choices)
        result[domain]=dict(families=o,mean={k:mean(v[k] for v in o.values()) for k in stats.keys()|choices.keys()})
    return result
if __name__=='__main__':print(json.dumps(report(),indent=2,sort_keys=True))
