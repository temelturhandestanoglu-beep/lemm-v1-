#pragma once
// Independent double oracle: spec equations + float32 prep constants + RG16F quantization.
#include <array>
#include <vector>
#include <cmath>
#include <algorithm>
using Pixel=std::array<double,4>;
using Fine=std::array<double,2>;
inline double dec(double c){return c<=.04045?c/12.92:std::pow((c+.055)/1.055,2.4);}
inline double enc(double c){return c<=.0031308?c*12.92:1.055*std::pow(c,1/2.4)-.055;}
inline bool finite(Pixel c){for(auto v:c)if(!std::isfinite(v))return false;return true;}
inline bool valid(Pixel c){return finite(c)&&c[0]>=0&&c[0]<=1&&c[1]>=0&&c[1]<=1&&c[2]>=0&&c[2]<=1;}
inline double light(Pixel p){double a=dec(p[0]),b=dec(p[1]),c=dec(p[2]);return double(.210454255f)*std::cbrt(double(.412221462f)*a+double(.536332548f)*b+double(.0514459945f)*c)+double(.793617785f)*std::cbrt(double(.211903498f)*a+double(.680699527f)*b+double(.107396960f)*c)-double(.00407204684f)*std::cbrt(double(.0883024633f)*a+double(.281718850f)*b+double(.629978716f)*c);}
inline double ss(double a,double b,double x){x=std::clamp((x-a)/(b-a),0.,1.);return x*x*(3-2*x);}
inline double prepLight(Pixel p){for(int c=0;c<3;++c)p[c]=std::fmax(p[c],0.);return light(p);}
inline std::vector<Fine> prepReference(const std::vector<Pixel>& p,const std::vector<Pixel>& n,int w,int h){std::vector<Fine> f(p.size());int weights[]={1,4,6,4,1};for(int y=0;y<h;++y)for(int x=0;x<w;++x){double mean=0;for(int v=-2;v<=2;++v)for(int u=-2;u<=2;++u){auto q=std::clamp(y+v,0,h-1)*w+std::clamp(x+u,0,w-1);mean+=(prepLight(n[q])-prepLight(p[q]))*weights[v+2]*weights[u+2]/256.;}int i=y*w+x;f[i]={double(_Float16(prepLight(n[i])-prepLight(p[i])-mean)),double(_Float16(prepLight(n[i])))};}return f;}
inline Pixel detailReference(int x,int y,int w,int h,const std::vector<Pixel>& p,const std::vector<Pixel>& n,const std::vector<Fine>& f,double strength){int i=y*w+x;auto out=n[i];if(!valid(out)){if(valid(p[i]))return p[i];return {0,0,0,std::isfinite(out[3])?out[3]:0};}
if(strength<=0||!valid(p[i])||w*h<=1)return out;
auto fc=f[i];if(!std::isfinite(fc[0])||!std::isfinite(fc[1]))return out;
double ln=light(out),lp=light(p[i]),d=ln-lp,raw=fc[0];if(std::min(ln,lp)<=0||raw*d<=0)return out;
double fine=std::copysign(std::min({std::max(std::abs(raw)-.0005,0.),std::abs(d),.02}),raw);
double l3=ln,h3=ln,l5=ln,h5=ln,support=0;int neighbors=0;
for(int v=-2;v<=2;++v)for(int u=-2;u<=2;++u){int qx=x+u,qy=y+v;if(qx<0||qx>=w||qy<0||qy>=h)continue;if(!valid(p[qy*w+qx]))return out;auto z=f[qy*w+qx];if(!std::isfinite(z[0])||!std::isfinite(z[1]))return out;l5=std::min(l5,z[1]);h5=std::max(h5,z[1]);if(std::abs(v)<=1&&std::abs(u)<=1){l3=std::min(l3,z[1]);h3=std::max(h3,z[1]);if(v||u){++neighbors;if(z[0]*raw>0)support+=ss(.125,.375,std::abs(z[0])/std::max(std::abs(raw),.0005));}}}
if(neighbors<2)return out;
double delta=strength*ss(.02,.10,std::min(lp,ln))*ss(.005,.02,h3-l3)*(1-ss(.10,.25,h5-l5))*(1-ss(.05,.15,std::abs(d)))*ss(1,3,support)*fine;
double target=std::clamp(ln+delta,l3-.002,h3+.002);target=std::clamp(target,ln*std::exp2(-.10/3),ln*std::exp2(.10/3));if((target-ln)*delta<0||std::abs(target-ln)<=1e-6)return out;
double gain=std::min(std::pow(target/ln,3),1/std::max({dec(out[0]),dec(out[1]),dec(out[2])}));if(std::abs(gain-1)<=1e-6)return out;for(int c=0;c<3;++c)out[c]=enc(dec(out[c])*gain);return valid(out)?out:n[i];}
