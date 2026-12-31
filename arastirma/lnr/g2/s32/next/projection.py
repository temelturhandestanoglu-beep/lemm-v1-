"""LNG3 v14. Measure rank in two charts, retaining the original achromatic cue."""
import torch
from frame import Adaptive
from contextnet import stencil
from radiance import luma

def features(x):
    # x/(.12+Y) maps every straight colour segment to another straight segment.
    # Never transform the pixels fed into either radiometric expert.
    a=stencil(x,9)
    lifted=stencil(x/(.12+luma(x)),9)[:,24:25]
    return torch.cat((a[:,:24],torch.maximum(a[:,24:25],lifted),a[:,25:]),1)

class Projected(Adaptive):
    version=14
    def layers(self,x,gate=None):
        if gate is None:gate=self.weight(x)
        f=features(x).permute(0,2,3,1)
        a,b,c=self.direct.predict(f)
        u,v,z=self.film.predict(f)
        y=z+(c-z)*gate[:,None,None,:]
        return tuple(t.permute(0,3,1,2) for t in (torch.cat((a,u),-1),torch.cat((b,v),-1),y))

def glsl(code):
    from package32 import unique
    # Reuse already decoded texture samples. No extra filtering or texture reads.
    src='vec3 anchor=x/(.12+l);\n'
    for i in range(24):
        src+=f'vec3 z{i}=v{i}/(.12+L(v{i}));\n'
    for i in range(24):
        src+=f'''{{vec3 u=z{i}-anchor,v=z{(i+5)%24}-anchor,d=abs(cross(u,v));
u=abs(u);v=abs(v);
ang=max(ang,max(max(d.x,d.y),d.z)/(.05+(max(max(u.x,u.y),u.z)+max(max(v.x,v.y),v.z))));
}}
'''
    return unique(code,'f[4]=aa/8.;',src+'f[4]=aa/8.;')

def cpp(code):
    from package32 import unique
    return unique(code,'g=sat((angle-.011f)*100);','''V lifted[24],origin;
            for(int t=0;t<3;t++)origin[t]=x[t]/(.12f+l);
            for(int i=0;i<24;i++){
                float scale=.12f+lum(pool[i]);
                for(int t=0;t<3;t++)lifted[i][t]=pool[i][t]/scale-origin[t];
            }
            for(int i=0;i<24;i++){
                auto a=lifted[i],b=lifted[(i+5)%24];
                float ma=0,mb=0,cross=0;
                for(int t=0;t<3;t++){
                    int u=(t+1)%3;
                    ma=max(ma,abs(a[t]));
                    mb=max(mb,abs(b[t]));
                    cross=max(cross,abs(a[t]*b[u]-a[u]*b[t]));
                }
                angle=max(angle,cross/(.05f+(ma+mb)));
            }
            g=sat((angle-.011f)*100);''')
