"""Overlapping RGB radiometry stencils and a compact learned light transport model."""
import torch
from torch import nn
from torch.nn import functional as F
from radiance import restore,luma

FAR=[(6,0),(-6,0),(0,7),(0,-7),(11,9),(-11,9),(11,-9),(-11,-9),
     (12,0),(-12,0),(18,0),(-18,0),(0,18),(0,-18),(15,15),(-15,-15)]
NEAR=[(1,0),(-1,0),(0,1),(0,-1)]
WIDTH={2:32,3:48,4:24,5:32,6:24,7:48,8:16,9:32,10:48,11:16,12:24}
DIM=24

def stencil(x,version=3):
    """Point coordinates in pixels relative to target. Radius 18. No strides."""
    h,w=x.shape[-2:]
    radius=30 if version>=9 else 18
    padded=F.pad(x,(radius,)*4,'replicate')
    def tap(dx,dy):return padded[...,radius+dy:radius+dy+h,radius+dx:radius+dx+w]
    u=[tap(*s) for s in NEAR]
    v=[tap(*s) for s in FAR]
    lum=luma(x)
    c=(x-lum)/(.06+lum)
    near=sum((z-x).abs().clamp(max=.16) for z in u)*1.5
    grad=sum((z-x).clamp(-.075,.075) for z in u)*2.
    far=sum(v)/16.
    # Detect a 2D span in color space. A single unlit foreground/background
    # blend has rank one, even for a diagonal or a subpixel transition.
    area=0*x[:,:1]
    variance=0*x
    for i,y in enumerate(v):
        a=y-x
        b=v[(i+5)%16]-x
        cross=torch.linalg.cross(a,b,dim=1)
        area=torch.maximum(area,cross.abs().amax(1,keepdim=True))
        variance=variance+(y-far).abs()
    confidence=((area-.014)*64).clamp(0,1)
    # Coherent luminous patch vs intervening slats. Overlapping vertical kernel.
    patches=[]
    for dx in (-6,6,-12,12,-18,18):
        q=tap(dx,-1)
        for dy in (0,1,2):q=torch.minimum(q,tap(dx,dy))
        patches.append(q)
    peak=torch.stack(patches).amax(0)
    gray=(1-80*(x.amax(1,keepdim=True)-x.amin(1,keepdim=True))).clamp(0,1)
    # A dark, bounded interruption of an otherwise bright achromatic surface.
    dip=(torch.minimum(lum,luma(v[8]))-luma(v[0])).relu()*gray
    dark=(lum-luma(v[10])).relu()*gray*(1-luma(v[10])*6).clamp(0,1)
    if version>=5:
        def stretch(z):return (z*7-1).clamp(0,1)
        # Dark near occluder with a recovered plateau along a light ray.
        level=torch.minimum(torch.minimum(luma(tap(2,0)),luma(tap(4,0))),luma(v[0]))
        dip=(lum-level).relu()*gray*stretch(luma(v[8])-level)
        # Suppress the far response when the intensity distribution is chromatic.
        purity=(1-40*sum((q.amax(1,keepdim=True)-q.amin(1,keepdim=True)) for q in v)).clamp(0,1)
        dip=dip*purity
        dark=dark*purity
    if version>=9:
        wide=[tap(*d) for d in [(-24,7),(24,-7),(8,24),(-8,-24),(-23,-17),(23,17),(21,-21),(-21,21)]]
        taps=v+wide
        avg,mag,tail=0,0,0
        angular=area*0
        for i,q in enumerate(taps):
            light=luma(q)
            chroma=(q-light)/(.06+light)
            avg=avg+chroma.clamp(-.75,.75)
            mag=mag+chroma.abs().clamp(max=.75)
            tail=tail+((.15-q)*8).clamp(0,1)
            a=q-x
            b=taps[(i+5)%24]-x
            cross=torch.linalg.cross(a,b,dim=1).abs().amax(1,keepdim=True)
            scale=a.abs().amax(1,keepdim=True)+b.abs().amax(1,keepdim=True)
            angular=torch.maximum(angular,cross/(.05+scale))
        confidence=((angular-.011)*100).clamp(0,1)
        dark=dark*stretch(luma(tap(30,0))-luma(v[10]))
        return torch.cat((x,c,near,grad,avg/8.,mag/8.,tail/12.,peak,confidence,dip,dark),1)
    f=torch.cat((x,c,near,grad,far,(far-luma(far))*3,variance*.25,peak,confidence,dip,dark),1)
    return f

class Context(nn.Module):
    def __init__(self,version):
        super().__init__()
        if version not in WIDTH:raise ValueError('LNG3 version')
        self.version=version
        self.w=w=WIDTH[version]
        self.a=nn.Linear(DIM,w)
        self.b=nn.Linear(w,w)
        self.light=nn.Linear(w,1)
        self.color=nn.Linear(w,2)
        self.cast=nn.Linear(2,1,bias=False)
        for part in [self.light,self.color,self.cast]:
            nn.init.zeros_(part.weight)
            if part.bias is not None:nn.init.zeros_(part.bias)
    def predict(self,f,local=False):
        z=f[...,:DIM]
        if local:z=F.pad(z[...,:12],(0,12))
        a=self.a(z).relu()
        b=self.b(a).relu()
        if self.version==2:
            gain=torch.ones_like(f[...,24:25])
        else:gain=f[...,24:25]
        g=self.light(b)*gain+self.cast(f[...,25:])*(1-gain)
        c=self.color(b)*gain
        red,blue=c.split(1,-1)
        d=g+torch.cat((red,-(.2126*red+.0722*blue)/.7152,blue),-1)
        return a,b,d
    def layers(self,x):
        return tuple(y.permute(0,3,1,2) for y in self.predict(stencil(x,self.version).permute(0,2,3,1)))
    def forward(self,x):return x+self.layers(x)[-1]
