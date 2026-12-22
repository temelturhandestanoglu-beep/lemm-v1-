"""Optional crosscheck against the previous 20..29 shader measurements."""
from summary import read, OUT
from pathlib import Path
import json,csv,sys
def main():
    old=read(OUT/'dev.csv')
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['scene','phase','method','checks','max_abs_diff'])
    for r in old:
        if r['method'] not in ['Sade','Ortak','Bolgesel']:continue
        k,j=int(r['scene']),int(r['phase'])
        z=json.loads(Path(f'bol/live/res{k}.json').read_text())['phases'][j][r['method']]
        d={**z['all']}
        for field,short in [('full','obj'),('empty','empty')]:
            for key,value in z[field].items():d[short+'_'+key]=value
        for age,point in enumerate(z['twin'],1):
            for key in ('power','area','toward'):d[f'twin_{key}{age}']=point[key]
        changes=[abs(r[key]-val) for key,val in d.items()]
        assert max(changes)<1e-7
        writer.writerow([k,j,r['method'],len(d),max(changes)])
if __name__=='__main__':main()
