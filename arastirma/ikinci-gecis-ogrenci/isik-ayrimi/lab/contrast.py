"""Supplementary sensitivity tables, omitting one scene at a time. No selection."""
import csv,sys
from summary import read,agg,OUT
def main():
    s=read(OUT/'fast.csv')+read(OUT/'zero.csv')
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['omit','method','toward_early','power_early','toward_all','power_all','frame'])
    for drop in [(),*[ (k,) for k in range(40,48)],(44,45)]:
        subset=[r for r in s if r['scene'] not in drop]
        for m in ['Sade','Komsu','Extra','Gercek2']:
            w.writerow(['+'.join(str(v) for v in drop) or 'none',m,*[agg(subset,m,key) for key in ['toward:early','power:early','toward:all','power:all','obj_err']]])
if __name__=='__main__':main()
