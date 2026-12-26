"""Read the published summary, not the pixels. Run with the two moving-sequence-results.json files."""
from pathlib import Path
from hashlib import sha256
import json
import sys
from statistics import fmean

def read(path, digest):
    data = Path(path).read_bytes().replace(b'\r\n',b'\n').rstrip()+b'\n'
    if sha256(data).hexdigest()!=digest:raise ValueError('unrecognized moving reference')
    records=json.loads(data)
    if len(records)!=12 or any(o['frames']!=len(o['psnr_db_per_frame']) or o['frames']!=10 for o in records.values()):
        raise ValueError('incomplete sequence')
    return records
def summary(data):
    corr=[]; delta=[]; per_size={}
    for name,s in data.items():
        a=s['psnr_db_per_frame']
        if a[0]!=s['psnr_db_first_frame'] or a[-1]!=s['psnr_db_last_frame']:
            raise ValueError('end frames do not match')
        corr.append(s['edit_corr_mean'])
        delta.append(round(a[-1]-a[0],3))
        per_size.setdefault(name.split('_')[-1],[]).append(s['psnr_db_mean'])
    return dict(sequences=len(delta),last_above_first=sum(x>0 for x in delta),
                delta_db_range=[min(delta),max(delta)],edit_corr_range=[min(corr),max(corr)],
                equal_scene_mean_db={k:round(fmean(v),4) for k,v in per_size.items()})
if __name__=='__main__':
    silver=read(sys.argv[1],'db2b58c29d252bfdf69f5076ec85bfed2583fcd91259f6c8ac4ad6503f620ebd')
    small=read(sys.argv[2],'dd6db23899dec1c8845d11e97e403c7c961e088bbb0a0cbdf7016cc5301a383c')
    if silver.keys()!=small.keys():raise ValueError('different scene sets')
    print(json.dumps(dict(Silver=summary(silver),Small=summary(small)),sort_keys=True,indent=2))
