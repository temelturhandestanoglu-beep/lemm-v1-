"""Synthetic 1080p chase camera image pair with independent car and road motion."""
from pathlib import Path
import argparse
import json
import shutil
import struct
import numpy as np

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('action',choices=('make','score'))
parser.add_argument('--road',type=int,required=True)
parser.add_argument('--car',type=int,required=True)
parser.add_argument('--out')
a=parser.parse_args()
w,h=1920,1080
yy,xx=np.ogrid[:h,:w]
def render(t):
    cx=960+round(a.car*t)
    road=yy>=410
    road_y=yy-round(a.road*t)
    sky=np.clip(141+(xx//101+yy//67)%3*11,0,255)
    asphalt=50+((xx//29+road_y//19)%2)*17+((xx*3+road_y*7)%23)
    for line in (654,1250):
        asphalt=np.where((abs(xx-line)<4)&(road_y%124<76),193,asphalt)
    asphalt=np.where((road_y%204)<2,91,asphalt)
    world=np.where(road,asphalt,sky)
    car=(yy>=483)&(yy<804)&(abs(xx-cx)<np.minimum(235,132+(yy-483)*1.2))
    body=np.clip(99+((xx-cx)//15+yy//14)%2*13+(yy-483)//5,0,255)
    lights=car&(yy>=693)&(yy<719)&(abs(xx-cx)>128)
    bumper=car&(yy>=744)&(yy<791)
    rear=np.where(lights,236,np.where(bumper,53+(xx-cx)%63//8,body))
    rgb=np.stack([np.where(car,rear,world),np.where(car,np.clip(rear-38,0,255),world),np.where(car,np.clip(rear-57,0,255),world),np.full((h,w),255)],axis=-1).astype('u1')
    return rgb,car,road
if a.action=='make':
    root=Path('inputs/timing-1080p');target=Path('inputs/controlled-road')
    shutil.copytree(root,target,dirs_exist_ok=True)
    for name in ('frame.bin','frame0.bin'):
        path=target/name
        buf=bytearray(path.read_bytes())
        assert len(buf)==204 and struct.unpack_from('<4I',buf,36)==(w,h,w,h)
        identity=np.eye(4,dtype='<f4').tobytes();buf[76:140]=identity;buf[140:204]=identity
        path.write_bytes(buf)
    for f in (0,1):
        rgb,car,road=render(f)
        rgb.tofile(target/f'color{f}.bin');rgb.tofile(target/f'backbuffer{f}.bin')
        np.where(car,.9375,np.where(road,.98,.999)).astype('<f4').tofile(target/f'depth{f}.bin')
        flow=np.zeros((h,w,2),'<f2')
        flow[:,:,1]=np.where(road,-a.road/h,0)
        flow[:,:,1][car]=0
        flow[:,:,0][car]=-a.car/w
        flow.tofile(target/('motion0.bin' if f==0 else 'motion10.bin'))
else:
    rgb,car,road=render(.5);ref=rgb[:,:,:3].astype(float)
    out=np.fromfile(a.out,np.uint8).reshape(h,w,4)[:,:,:3].astype(float)
    diff=np.abs(out-ref).mean(2)
    cx=960+round(a.car/2)
    rear=(abs(xx-cx)<250)&(yy>=736)&(yy<819)
    below=(abs(xx-cx)<248)&(yy>=804)&(yy<905)
    bottom=(yy>=1030)&(xx>=0)
    print(json.dumps(dict(road=a.road,car=a.car,bumper_mae=diff[rear].mean(),road_below_mae=diff[below].mean(),bottom_strip_mae=diff[bottom].mean(),bumper_outliers_over_24=int((diff[rear]>24).sum()),full_mae=diff.mean())))
