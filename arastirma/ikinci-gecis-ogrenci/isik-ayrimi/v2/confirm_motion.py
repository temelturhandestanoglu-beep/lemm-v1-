"""Test-only, no network predictions used. Accuracy measures detection and not image quality."""
from collections import defaultdict
import csv,sys
import numpy as np,cv2
from inputs import vector
from gate import detect
from motion import robust
from motion_unseen import KEYS,scene
from subpixel import recover

def main():
    cv2.setNumThreads(1)
    out=csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(['scene','kind','motion','method','pixels','true','tp','fp','lights','light_fp','precision','recall','fpr'])
    pooled=defaultdict(lambda:np.zeros(6,'i8'))
    def emit(k,g,v):
        n,p,tp,fp,light,lost=map(int,v)
        out.writerow([k,*g,*v,tp/(tp+fp) if tp+fp else '',tp/p if p else '',fp/(n-p)])
    for k in KEYS:
        for kind in ('obj','empty'):
            c=scene(k,empty=kind=='empty')
            a,b=c['exposed'][3:],c['fast'][3:]
            for case in ('exact','noise','half'):
                mv=vector(c,k,case)
                for name,hit in [('Komsu',detect(c['x'],mv)),('V2',robust(c['x'],mv)[0]),('Recover',recover(c['x'],mv)[0])]:
                    g=(kind,case,name)
                    m=hit[3:]
                    values=np.array([m.size,a.sum(),(m&a).sum(),(m&~a).sum(),b.sum(),(m&b).sum()])
                    pooled[g]+=values
                    emit(k,g,values)
    for g,v in pooled.items():emit('all',g,v)
if __name__=='__main__':main()
