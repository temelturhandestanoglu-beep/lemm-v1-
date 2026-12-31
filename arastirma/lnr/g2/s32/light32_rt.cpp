// Light32 CPU reference. Numeric scene objects are specified by the Python generator.
#include <algorithm>
#include <cmath>
#include <vector>

namespace {
using namespace std;
struct V {
    double x,y,z;
    V operator +(V b) const {return {x+b.x,y+b.y,z+b.z};}
    V operator -(V b) const {return {x-b.x,y-b.y,z-b.z};}
    V operator *(V b) const {return {x*b.x,y*b.y,z*b.z};}
    V operator *(double s) const {return {x*s,y*s,z*s};}
};
double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
V norm(V a){return a*(1./sqrt(max(1.e-15,dot(a,a))));}
V inv(V a){return {1./(a.x==0?1e-20:a.x),1./(a.y==0?1e-20:a.y),1./(a.z==0?1e-20:a.z)};}
struct Body {
    int shape,mat,part;
    V p,r,albedo,low,high,ir;
    explicit Body(const double *v):shape(int(v[0])),mat(int(v[1])),part(int(v[2])),
        p{v[3],v[4],v[5]},r{v[6],v[7],v[8]},albedo{v[9],v[10],v[11]},
        low(p-r),high(p+r),ir(inv(r)){}
};
struct Hit {int id; double t;};
struct World {
    vector<Body> objects;
    V key[5],fill,keyRGB,fillRGB,eye;
    double ambient,phase;
    Hit trace(V p,V d,bool twin,double cap=200.,bool shadow=false) const {
        Hit hit{-1,cap};
        V reciprocal=inv(d);
        for(int i=int(twin);i<int(objects.size());++i){
            const Body& b=objects[i];
            V lo=(b.low-p)*reciprocal, hi=(b.high-p)*reciprocal;
            double a=max(max(min(lo.x,hi.x),min(lo.y,hi.y)),min(lo.z,hi.z));
            double c=min(min(max(lo.x,hi.x),max(lo.y,hi.y)),max(lo.z,hi.z));
            if(c<max(a,.00001)||a>=hit.t)continue;
            if(b.shape==1){
                V q=(p-b.p)*b.ir,u=d*b.ir;
                double aa=dot(u,u),bb=dot(q,u),cc=dot(q,q)-1,disc=bb*bb-aa*cc;
                if(disc<0)continue;
                a=(-bb-sqrt(disc))/aa;
            }
            if(a<=.00001||a>=hit.t)continue;
            hit={i,a};
            if(shadow)break;
        }
        return hit;
    }
    V normal(const Body& b,V p) const {
        V q=(p-b.p)*b.ir;
        if(b.shape)return norm(q*b.ir);
        if(abs(q.x)>abs(q.y)&&abs(q.x)>abs(q.z))return {copysign(1.,q.x),0,0};
        if(abs(q.y)>abs(q.z))return {0,copysign(1.,q.y),0};
        return {0,0,copysign(1.,q.z)};
    }
    struct Shade {V low,high; double shade,contact,rough;};
    Shade shade(Hit hit,V p,bool twin,int flags) const {
        const Body& b=objects[hit.id];
        const int m=b.mat;
        V n=normal(b,p),q=p+n*.001;
        V t=norm(V{n.z,0,-n.x});
        if(abs(n.y)>.999)t={1,0,0};
        V u={n.y*t.z-n.z*t.y,n.z*t.x-n.x*t.z,n.x*t.y-n.y*t.x};
        double x=p.x+phase,y=p.y-phase;
        double wave=sin(1.7*x+.9*y)+cos(1.1*y);
        double thread=sin(x*2.6+sin(y*.41));
        double weave=sin(2.68*x)*cos(2.67*y);
        double crack=exp(-80*pow(sin(.41*y+.52*sin(.52*x)),2));
        double detail[]={0,.012*wave,.32*thread,.26*weave,.022*wave,.056*wave-.6*crack,.18*thread};
        double rough[]={.77,.64,.5,.84,.28,.65,.54};
        const double r=clamp(rough[m]+.065*wave,.15,.95);
        V base=b.albedo*(1+detail[m]);
        double bump[]={0,.008,.085,.093,.014,.065+.23*crack,.048};
        V micro=norm(n+(t*thread+u*weave)*bump[m]);
        bool lit[5];
        int clear=0;
        for(int i=0;i<5;i++){
            lit[i]=trace(q,key[i],twin,200.,true).id<0;
            clear+=lit[i];
        }
        bool side=trace(q,fill,twin,200.,true).id<0;
        // Three directions on a cosine-weighted hemisphere, for one-bounce gather and contact.
        V indirect{};
        double near=0;
        for(int a=0;a<3;a++){
            double theta=a*2.094395102393195+phase;
            V d=n*.6+(t*cos(theta)+u*sin(theta))*.8;
            Hit h=trace(q,d,twin,34.);
            if(h.id<0)continue;
            V point=q+d*h.t;
            const Body& reflector=objects[h.id];
            V rn=normal(reflector,point);
            double cosine=max(0.,dot(rn,key[0]));
            if(cosine>0&&trace(point+rn*.001,key[0],twin,200.,true).id>=0)cosine=0;
            indirect=indirect+reflector.albedo*(keyRGB*cosine+V{1,1,1}*ambient)*(1./3.);
            near+=max(0.,1-h.t/5.)/3.;
        }
        V reflection{};
        if(m==4){
            V direction=n*(2*dot(n,eye))-eye;
            Hit h=trace(q,direction,twin);
            if(h.id>=0)reflection=objects[h.id].albedo*.7;
            else reflection=keyRGB*(.12+.54*pow(max(0.,dot(direction,fill)),8));
        }
        auto eval=[&](int bits){
            V sn=bits&32?micro:n;
            double roughness=bits&4?r:rough[m];
            double kd=m==4?.48:1;
            V lambert{};
            int count=bits&1?5:1;
            for(int i=0;i<count;i++)
                if(lit[i])lambert=lambert+keyRGB*(max(0.,dot(sn,key[i]))/count);
            if(side)lambert=lambert+fillRGB*max(0.,dot(sn,fill));
            double ao=bits&16?1-.65*near:1;
            V ambientRGB=V{1.,1.,1.}*ambient;
            V energy=base*((lambert+ambientRGB*ao+(bits&2?indirect:V{}))*kd);
            double exponent=2./(roughness*roughness)-2.;
            if(lit[0])energy=energy+keyRGB*((m==4?.61:.035)*pow(max(0.,dot(sn,norm(key[0]+eye))),exponent));
            if(bits&8)energy=energy+reflection*(.45*(1.-roughness));
            return energy;
        };
        return {eval(0),eval(flags),1-clear*.2,near,r};
    }
};
void rgb(float* out,V v,double exposure){
    auto tone=[&](double z){z=max(0.,z*exposure);return float(z/(1.+z));};
    out[0]=tone(v.x);out[1]=tone(v.y);out[2]=tone(v.z);
}
}

extern "C" int light32_trace(const double* data,int count,const double* cfg,int flags,
                             int width,int height,float* out){
    World s;
    for(int i=0;i<count;i++)s.objects.emplace_back(data+12*i);
    const double angle=cfg[0],tx=cfg[1],ty=cfg[2],cs=cos(angle),sn=sin(angle);
    s.eye={sn,0,cs};
    const double x=cfg[3],y=cfg[4],r=cfg[5];
    s.key[0]=norm({x,y,1});
    s.key[1]=norm({x-r,y,1});s.key[2]=norm({x+r,y,1});
    s.key[3]=norm({x,y-r,1});s.key[4]=norm({x,y+r,1});
    s.fill=norm({.53,.46,1});
    s.keyRGB={cfg[6],cfg[7],cfg[8]};
    s.fillRGB={cfg[9],cfg[10],cfg[11]};
    s.ambient=cfg[12];s.phase=cfg[13];
    for(int j=0;j<height;j++)for(int i=0;i<width;i++,out+=24){
        double u=cfg[15]+i*cfg[17],v=cfg[16]+j*cfg[17];
        V origin=V{tx+cs*u,ty+v,-sn*u}+s.eye*120;
        V dir=s.eye*(-1);
        Hit h=s.trace(origin,dir,false),h0=h.id==0?s.trace(origin,dir,true):h;
        if(h.id<0||h0.id<0)return 1;
        V p=origin+dir*h.t,p0=origin+dir*h0.t;
        auto a=s.shade(h,p,false,flags),b=s.shade(h0,p0,true,flags);
        rgb(out,a.low,cfg[14]);rgb(out+3,a.high,cfg[14]);
        rgb(out+6,b.low,cfg[14]);rgb(out+9,b.high,cfg[14]);
        out[12]=float(h.id+1);out[13]=float(s.objects[h.id].mat);
        out[14]=float(h.t);out[15]=float(h0.t);
        out[16]=float(p.x);out[17]=float(p.z);out[18]=float(p0.x);out[19]=float(p0.z);
        out[20]=float(a.shade);out[21]=float(a.contact);out[22]=float(a.rough);
        out[23]=float(s.objects[h.id].part);
    }
    return 0;
}
