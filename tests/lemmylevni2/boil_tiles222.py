"""Replay the actual old and tiled Filter neighbourhoods on a CPU, including border lanes.

The test uses one coroutine per shader lane to execute the shared-memory barrier.
Counts are source-level texture loads, not GPU timings or physical DRAM accesses.
The Windows replay remains responsible for final pixel and history equivalence.
"""
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
path = 'OptiScaler/dlssnr/amd/BoilFilter.h'
review = runpy.run_path(str(here / 'timing_review217.py'))
raw = (root / path).read_bytes().replace(b'\r\n', b'\n')
prior = review['undo'](path, raw, review['REVIEW_BOIL222'][path])


def literal(data):
    return data.decode('utf8').split('BoilFilterShader[] = R"(', 1)[1].split(')";', 1)[0]


old, new = map(literal, (prior, raw))
assert sha256(new.encode()).hexdigest() == 'f8dbed5cdda016c1ce0712dbf8e7af0daa6707dbbd4ec4fb1c1137849e819806'
assert sha256(old.encode()).hexdigest() == 'f81b511958faed80ae5bf598f98122a67e18ea4684fd04d6705eb2cb37974d60'
start = '[numthreads(8,8,1)]void Filter('
stop = 'float3 li=Cubic(lastIn,x)'
assert new.startswith(old[:old.index(start)])
assert old[old.index(stop):] == new[new.index(stop):]
assert 'groupshared float2 changeTile[14][14];' in new
assert 'groupshared float4 colourTile[10][10];' in new
assert new.count('GroupMemoryBarrierWithGroupSync();') == 1


def translate(shader, name):
    # Only the two neighbourhood loops and their input staging differ.
    # Keep the original coordinates, texture calls, branch order and reductions.
    body = shader.split(start, 1)[1].split('{', 1)[1].split(stop, 1)[0]
    body = body.replace('.xy', '').replace('uint ', 'int ')
    body = body.replace('return;', 'co_return;')
    body = body.replace('GroupMemoryBarrierWithGroupSync();', 'co_await std::suspend_always{};')
    body = re.sub(r'(?<!\w)\.(173|06)\b', r'.\1f', body)
    return 'Lane '+name+'(int2 id,int lane,int2 local,int2 group){\n'+body+r"""
        assert(!completed[lane]); completed[lane]=3;
        trace[lane]={o,e,eo,r,lo,hi,n,cross,var,mean,k,ilo,ihi};
        co_return;
    }
    assert(!completed[lane]); completed[lane]=2;
    trace[lane]={o,e,eo,r,{},{},0,0,0,0,0,0,0};
    co_return;
}
"""


harness = r"""
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <coroutine>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

using std::min;
using std::max;
using std::exp;
struct int2 {
    int x,y;
    int2(int a=0):x(a),y(a){}
    int2(int a,int b):x(a),y(b){}
    int2 operator+(int2 b) const {return {x+b.x,y+b.y};}
    int2 operator-(int2 b) const {return {x-b.x,y-b.y};}
    int2 operator*(int n) const {return {x*n,y*n};}
};
using uint2=int2;
int2 int3(int2 p,int mip){assert(!mip);return p;}
struct float2 {float x,y;};
struct float3 {
    float x,y,z;
    float3(float c=0):x(c),y(c),z(c){}
    float3(float a,float b,float c):x(a),y(b),z(c){}
    float3 operator-(float3 a) const{return {x-a.x,y-a.y,z-a.z};}
};
struct float4 {
    float3 rgb;float a;
    float4(float3 v={},float t=0):rgb(v),a(t){}
    float4(float c):rgb(c),a(c){}
};
float3 min(float3 a,float3 b){return {min(a.x,b.x),min(a.y,b.y),min(a.z,b.z)};}
float3 max(float3 a,float3 b){return {max(a.x,b.x),max(a.y,b.y),max(a.z,b.z)};}
float saturate(float x){return std::clamp(x,0.f,1.f);}
float dot(float3 a,float3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
const float3 luma(.2126f,.7152f,.0722f);
float preExposure;
int w,h,width,height,history;
struct Cost {int result=0,cur=0,delta=0,encode=0;};
Cost cost;
float3 E(float3 c){
    ++cost.encode;
    auto encode=[](float v){
        v=std::clamp(v,0.f,65504.f)/preExposure;v/=1+v;
        return v<=.0031308f?v*12.92f:1.055f*std::pow(v,1.f/2.4f)-.055f;
    };
    return {encode(c.x),encode(c.y),encode(c.z)};
}
int2 Clamp(int2 p){return {std::clamp(p.x,0,w-1),std::clamp(p.y,0,h-1)};}
int address(int2 p,bool padded){
    assert(p.x>=0 && p.y>=0 && p.x<(padded?width:w) && p.y<(padded?height:h));
    return p.y*width+p.x;
}
struct Pixel {float4 raw,cur;float2 d;bool valid;};
std::vector<Pixel> image;
struct {
    float4 Load(int2 p){++cost.result;return image[address(p,true)].raw;}
} result;
struct {
    float4 Load(int2 p){++cost.cur;return image[address(p,false)].cur;}
} curIn;
struct {
    float2 Load(int2 p){++cost.delta;return image[address(p,false)].d;}
} change;
// Inputs to cubic history sampling are compared here. WARP checks full output textures.
struct Trace {
    float4 raw;
    float3 e,eo,r,lo,hi;
    float n,cross,var,mean,k,ilo,ihi;
};
static_assert(sizeof(Trace)==26*sizeof(float));
Trace trace[64]{};
int completed[64]{};
struct {
    void GetDimensions(int& ow,int& oh){ow=width;oh=height;}
    float4& operator[](int2 p){
        address(p,true);int i=(p.y%8)*8+p.x%8;
        assert(!completed[i]);completed[i]=1;
        return trace[i].raw;
    }
} output;
float2 Last(int2 p){return {image[address(p,false)].valid?.5f:-1.f,.5f};}
bool Inside(float2 x){return history && x.x>=0 && x.y>=0 && x.x<w && x.y<h;}

// A lane suspends at the original HLSL barrier. Any subgroup return before a
// necessary barrier fails the 64-lane rendezvous check, even for clipped frames.
struct Lane {
    struct promise_type {
        Lane get_return_object(){return {std::coroutine_handle<promise_type>::from_promise(*this)};}
        std::suspend_never initial_suspend(){return {};}
        std::suspend_always final_suspend() noexcept{return {};}
        void return_void(){}
        void unhandled_exception(){std::abort();}
    };
    std::coroutine_handle<promise_type> handle{};
};
template<class T> struct Cell {
    T value{};
    int writes=0;
    void operator=(T v){assert(!writes);++writes;value=v;}
    operator T() const {assert(writes==1);return value;}
};
Cell<float2> changeTile[14][14];
Cell<float4> colourTile[10][10];
@SHADERS@
struct Outcome {Trace lanes[64];int states[64];Cost loads;};
using Shader=Lane(*)(int2,int,int2,int2);
Outcome launch(Shader fn,int2 g){
    cost={};std::fill_n(trace,64,Trace{});std::fill_n(completed,64,0);
    for(auto& row:changeTile)for(auto& cell:row)cell.writes=0;
    for(auto& row:colourTile)for(auto& cell:row)cell.writes=0;
    Lane lanes[64];int arrived=0;
    for(int l=0;l<64;++l){
        int2 local(l%8,l/8);
        lanes[l]=fn(g*8+local,l,local,g);
        arrived+=!lanes[l].handle.done();
    }
    const bool fill=(fn==tiled && history && g.x*8<w && g.y*8<h);
    assert(arrived==(fill?64:0));
    for(auto& row:changeTile)for(auto& cell:row)assert(cell.writes==int(fill));
    for(auto& row:colourTile)for(auto& cell:row)assert(cell.writes==int(fill));
    for(auto& lane:lanes) {
        if(arrived)lane.handle.resume();
        assert(lane.handle.done());lane.handle.destroy();
    }
    Outcome out{};
    std::copy_n(trace,64,out.lanes);
    std::copy_n(completed,64,out.states);
    out.loads=cost;
    return out;
}
int cases=0,blocks=0,active=0,accepted=0,padding=0,skipped=0,hot=0;
void run(int rw,int rh,int margin,int percent,float pre,bool past) {
    ++cases;w=rw;h=rh;history=past;preExposure=pre;
    width=w+margin;height=h+margin;
    image.resize(width*height);std::mt19937 rng(w*611+h*73+percent);
    for(auto& p:image){
        auto seed=[&](){return float(int(rng()%65504)-1927);};
        auto frac=[&](){return float(rng()%1024)/1024;};
        p.cur={{frac(),frac(),frac()},frac()};
        p.raw={{seed(),frac()*.003f,frac()},seed()};
        p.d={seed()/256,seed()/256};p.valid=int(rng()%100)<percent;
    }
    for(int by=0;by<height;by+=8)for(int bx=0;bx<width;bx+=8){
        blocks++;
        int2 group(bx/8,by/8);
        const auto ref=launch(original,group),out=launch(tiled,group);
        for(int i=0;i<64;i++){
            int x=bx+i%8,y=by+i/8;
            int state=0;
            if(x>=width||y>=height) ++skipped;
            else if(x>=w||y>=h) {state=1;++padding;}
            else {++active;state=(past && image[y*width+x].valid)?3:2;accepted+=state==3;}
            assert(ref.states[i]==state && out.states[i]==state);
            assert(!std::memcmp(&ref.lanes[i],&out.lanes[i],sizeof(Trace)));
        }
        if(bx+8<=w && by+8<=h && past && percent==100){
            ++hot;
            assert(ref.loads.delta==1600 && ref.loads.result==640 && ref.loads.cur==640 && ref.loads.encode==640);
            assert(out.loads.delta==196 && out.loads.result==100 && out.loads.cur==100 && out.loads.encode==100);
        }
        if(!past || bx>=w || by>=h)assert(!out.loads.delta && out.loads.result==ref.loads.result &&
                         out.loads.cur==ref.loads.cur && out.loads.encode==ref.loads.encode);
    }
}
int main(){
    for(int x:{1,2,7,8,9,13,15,16,17,67,81})for(int y:{1,6,7,8,9,16,43})
    for(int margin:{0,13})for(float pre:{.03125f,1.f,256.f})for(int valid:{0,22,100})
    for(bool past:{false,true})run(x,y,margin,valid,pre,past);
    assert(cases==2772 && blocks==31770 && active==764640 && padding==852462 && skipped==416178 && hot==1404);
    std::printf("PASS boil_tiles222 %d cases, %d groups, %d pixels, %d history, %d padded, %d clipped\n",
        cases,blocks,active,accepted,padding,skipped);
    std::printf("PASS %d full history groups, Filter neighborhood Load 2880 -> 396, E 640 -> 100 per 8x8 group\n",hot);
}
"""
program = harness.replace('@SHADERS@', translate(old, 'original')+translate(new, 'tiled'))
with tempfile.TemporaryDirectory() as folder:
    exe = Path(folder)/'boil_tiles'
    command = [os.getenv('CXX', 'g++'), '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror',
               '-Wno-unused-parameter', '-Wno-unused-variable', '-ffp-contract=off',
               '-no-pie', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
               '-x', 'c++', '-', '-o', exe]
    subprocess.run(command, input=program, text=True, check=True, timeout=120)
    subprocess.run([exe], check=True, timeout=90)
