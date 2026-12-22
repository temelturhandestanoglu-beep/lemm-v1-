"""Exploratory robustness checks on the eight test scenes, grouped by scene."""
from summary import agg,read,OUT,Path
from statistics import mean,median
from itertools import product
from math import comb
import csv,sys

def report(s,f):
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow(['metric','sade','candidate','change_pct','wins','median_difference','leave_one_out_min_pct','leave_one_out_max_pct','top_two_share_of_gross_improvement_pct','two_sided_signflip_descriptive'])
    for key in ('toward:early','power:early','toward:all','power:all','power','obj_err','obj_chroma','obj_flick'):
        ss=[agg(s,'Sade',key,k) for k in range(40,48)]
        cand=[agg(s,'Komsu',key,k) for k in range(40,48)]
        d=[x-y for x,y in zip(cand,ss)]
        improved=sorted([-xx for xx in d if xx<0],reverse=True)
        n=len(improved)
        share=sum(improved[:2])/sum(improved)*100 if n else ''
        count=sum(abs(sum(a*b for a,b in zip(d,mask)))>=abs(sum(d))-1e-10 for mask in product((-1,1),repeat=8))
        def effect(rows):return ((agg(rows,'Komsu',key)/agg(rows,'Sade',key))-1)*100
        leave=[effect([r for r in s if r['scene']!=k]) for k in range(40,48)]
        writer.writerow([key,agg(s,'Sade',key),agg(s,'Komsu',key),effect(s),n,median(d),min(leave),max(leave),share,count/256])
if __name__=='__main__':
    s=read(OUT/'fast.csv')
    assert len(s)==96
    report(s,sys.stdout)
