"""Replay motion, neighbour sampling and final colour as three Vulkan stages on Sade."""
from verify import HERE,device
from color import check
from inputs import vector
from unseen import scene,KEYS
from motion import robust
from gate import track,local_style
from balanced import refine
from pathlib import Path
import numpy as np,sys,time,csv,cv2
def main():
    cv2.setNumThreads(1)
    out=csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(['scene','mode_motion','phase','prior_errors','rgb_scalars','active_scalars','different','max_abs','max_fp16_steps','active_tolerance_steps','over_tolerance'])
    stages=[(0,0,10),(1,1,9)]+[(2,t,1) for t in range(1,10)]
    cases=[(k,'exact') for k in KEYS]+[(60,'noise'),(61,'noise'),(64,'half'),(65,'half')]
    failures=0
    with device(HERE/'motion.comp',(5,3,0,4),stages) as motion_vk, \
         device(HERE/'transfer.comp',(9,0,0,3),[(0,0,10)]) as transfer_vk, \
         device(HERE/'color.comp',(12,0,3,3),[(0,t,1) for t in range(10)]) as color_vk:
        pending=[(k,case,mode) for k,case in cases for mode in ('obj','twin','empty')]
        while pending:
            for k,case,mode in pending.copy():
                path=Path('v2/cache')/f'{case}_{mode}{k}.npz'
                if not path.exists():continue
                with np.load(path) as z:frames=z['sade'].astype('f')
                c=scene(k,empty=mode=='empty',twin=mode=='twin')
                x,mv=c['x'],vector(c,k,case)
                hit,filtered=robust(x,mv)
                age=track(hit,filtered)
                data=motion_vk(x,mv)
                vk_m=data[:2].view('f').transpose(1,2,3,0)
                vk_age=data[3,...,None]
                diff=sum(int(np.count_nonzero(a!=b))for a,b in [(vk_m,filtered),(data[2],hit),(data[3],age)])
                for ph,s in enumerate(frames):
                    local=local_style(x,filtered,s,age)
                    cpu=refine(x,filtered,s,age,local)
                    old=transfer_vk(x,vk_m,s,vk_age).view('f').transpose(1,2,3,0)
                    cur=color_vk(x,vk_m,s,vk_age,old).view('f').transpose(1,2,3,0)
                    errors=diff+np.count_nonzero(old!=local)
                    failures+=check(out,k,mode+'_'+case,ph,cpu,cur,age,errors)
                    del old,cur,cpu,local
                pending.remove((k,case,mode))
            if pending:time.sleep(4)
    if failures:raise SystemExit(f'{failures} mismatches or above tolerance')
if __name__=='__main__':main()
