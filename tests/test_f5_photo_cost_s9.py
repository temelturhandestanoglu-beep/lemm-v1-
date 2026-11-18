#!/usr/bin/env python3
"""Extract actual HLSL for CPU differential checks. Not GPU/driver/FPS proof.
Regression: repeated exact candidate costs, stale cost after regional blending,
approximate candidate reuse and cross-invocation cache must not pass.
"""
import argparse, hashlib, json, subprocess
from pathlib import Path
from test_smooth_region163 import method, cpp

HARNESS = r'''
void Require(bool b,const char* msg){if(!b){std::cerr<<"FAIL "<<msg<<'\n';std::exit(1);}}
void CheckSampler(){
 size=int2(8,8);CameraPrevious.mode=3;CameraPrevious.value=1.f;
 struct Sample{float x,y,want;};
 const Sample samples[]={{2.f,3.5f,9.f},{2.25f,3.5f,9.25f},{-1.f,3.25f,6.5f},
                         {8.f,-1.f,7.f},{8.f,8.f,21.f},{3.5f,8.f,17.5f}};
 for(const auto&s:samples){float got=CameraPrevious.SampleLevel(Linear,float2((s.x+.5f)/8.f,(s.y+.5f)/8.f),0);
  Require(std::abs(got-s.want)<1e-6f,"bilinear XY/clamp sampler contract");}
 std::cout<<"sampler_checks=6 passed\n";
}
void Setup(int seed,bool dep,bool look,int2 p=int2(8,8),int2 dimensions=int2(1280,720),int depthCase=0){
 size=dimensions;inputOrigin=(p>>4)*16;
 depthMatching=dep;lookWeights=look;hasGlobal=2;hasHistory=seed%2;hasAge=1;stillFrames=8;ageValue=0;
 CameraPrevious.mode=2;CameraPrevious.phase=2+seed%11;
 CameraPrevious.value=seed%3==0?.05f:1.f;History.value=float4(.5f,.1f,0,0);
 lookRange=.03f+float(seed%4)*.02f;lookDistance=4.f+float(seed%5);
 for(int e=0;e<576;++e){int2 q=clamp(inputOrigin+int2(e%24-4,e/24-4),0,size-1);
  gGuideLuma[e]=lumaInput[e]=CameraPrevious.Read(q.x,q.y)*.97f;
  float depth=depthCase==1?1.f+.04f*float((q.x+q.y)%3):1.f;
  if(depthCase==2&&(q.x!=p.x||q.y!=p.y))depth=2.f;
  gSurface[e]=depthInput[e]=depth;gTile[e]=flowInput[e]=float4(.5f,.2f,.3f,.7f);}
}
struct R{float2 m;float s;unsigned calls,reads;};
R Run(bool baseline,float2 m,float2 r,float2 camera,bool cached,float conflict,float coherence,float st,float ev,float support,int2 p=int2(8,8),bool affine=false){
 GlobalFlow.affine=true;
 GlobalFlow.a=float4(camera.x,affine?.7f:0.f,affine?-.3f:0.f,1);
 GlobalFlow.b=float4(camera.y,affine?-.2f:0.f,affine?.5f:0.f,.8f);costCalls=sampleReads=0;
 auto o=baseline?before::CameraFuse(p,m,st,ev,cached,r,conflict,coherence,support)
                :after::CameraFuse(p,m,st,ev,cached,r,conflict,coherence,support);
 return {o,support,costCalls,sampleReads};
}
bool Equal(const R&a,const R&b){return asuint(a.m.x)==asuint(b.m.x)&&asuint(a.m.y)==asuint(b.m.y)&&asuint(a.s)==asuint(b.s);}
void Compare(const char* name,float2 m,float2 r,float2 c,int2 p,bool cached=true,bool affine=false,bool noCost=false){
 auto a=Run(true,m,r,c,cached,.8f,.9f,.01f,.01f,.2f,p,affine);
 auto b=Run(false,m,r,c,cached,.8f,.9f,.01f,.01f,.2f,p,affine);
 if(!Equal(a,b)){std::cerr<<"scenario="<<name<<'\n';Require(false,"extended motion/support mismatch");}
 Require(b.calls<=a.calls&&b.reads==16*b.calls,"extended cost/sample count");
 if(noCost)Require(a.calls==0&&b.calls==0,"foreground edge must skip photometric costs");
 std::cout<<"PASS "<<name<<" calls="<<a.calls<<"->"<<b.calls<<'\n';
}
void Extended(){
 Setup(3,false,true);Compare("fractional-y",{0,.625f},{0,.625f},{1,-.375f},{8,8});
 Setup(4,false,true);Compare("fractional-diagonal",{.375f,.625f},{-.625f,.375f},{-.625f,.375f},{8,8});
 const int2 positions[]={{0,0},{32,0},{0,18},{32,18},{0,8},{32,8},{8,0},{8,18},{15,8},{16,8}};
 const char* names[]={"top-left","top-right","bottom-left","bottom-right","left-edge","right-edge",
                      "top-edge","bottom-edge","tile-left","tile-right"};
 for(int i=0;i<10;++i){Setup(3+i,i%2==0,true,positions[i],{33,19},1);
  Compare(names[i],{.375f,.625f},{-.625f,.375f},{.375f,.625f},positions[i]);}
 Setup(5,true,true,{16,9},{33,19},1);Compare("affine-camera",{.375f,.625f},{-.625f,.375f},{2.125f,-.875f},{16,9},true,true);
 Setup(5,true,true,{16,9},{33,19},1);Compare("uncached-depth-weights",{.375f,.625f},{-.625f,.375f},{2.125f,-.875f},{16,9},false,true);
 Setup(5,true,true,{16,9},{33,19},2);Compare("foreground-early-return",{1,2},{3,4},{5,6},{16,9},true,false,true);
 // Identical keys must still use each pixel/frame's own texture and weights.
 const int2 sequence[]={{8,8},{24,8},{24,8},{8,8}};
 const int seeds[]={3,3,7,8};
 const char* sequenceNames[]={"sequence-pixel-a","sequence-pixel-b","sequence-frame-change","sequence-weight-change"};
 for(int i=0;i<4;++i){Setup(seeds[i],i>=2,i!=2,sequence[i],{33,19},i>=2?1:0);
  Compare(sequenceNames[i],{1,.5f},{2,.25f},{1,.5f},sequence[i]);}
 std::cout<<"extended_scenarios=19 passed\n";
}
int main(){
 CheckSampler();CheckKeys();
 struct Case{const char* name;float2 m,r,c;bool cached;float conflict;unsigned calls;};
 const Case cases[]={
 {"all-same",{1,2},{1,2},{1,2},true,.8f,1},
 {"regional-same",{1,2},{1,2},{3,4},true,.8f,2},
 {"camera-original",{1,2},{3,4},{1,2},true,.8f,2},
 {"camera-regional",{1,2},{3,4},{3,4},true,.8f,2},
 {"distinct",{1,2},{3,4},{5,6},true,.8f,3},
 {"close-not-equal",{1,2},{std::nextafter(1.f,2.f),2},{1,std::nextafter(2.f,3.f)},true,.8f,3},
 {"signed-zero",{0.f,-0.f},{-0.f,0.f},{0.f,0.f},true,.8f,3},
 {"no-region-camera-same",{1,2},{9,9},{1,2},true,0.f,1},
 {"no-region-camera-diff",{1,2},{9,9},{3,4},true,0.f,2},
 {"uncached-same",{1,2},{1,2},{1,2},false,.8f,2},
 {"uncached-distinct",{1,2},{3,4},{5,6},false,.8f,2},
 {"zero-all-same",{0,0},{0,0},{0,0},true,1.f,1},
 {"post-blend-not-original",{4,0},{0,0},{0,0},true,1.f,2}};
 unsigned failures=0,oldCalls=0,newCalls=0;
 for(const auto&c:cases){Setup(3,false,true);auto a=Run(true,c.m,c.r,c.c,c.cached,c.conflict,.9f,.01f,.01f,.2f);auto b=Run(false,c.m,c.r,c.c,c.cached,c.conflict,.9f,.01f,.01f,.2f);
  bool pass=Equal(a,b)&&b.calls==c.calls&&b.reads==16*b.calls;
  std::cout<<(pass?"PASS ":"FAIL ")<<c.name<<" calls="<<a.calls<<"->"<<b.calls<<" expected="<<c.calls<<" bitwise="<<Equal(a,b)<<'\n';failures+=!pass;oldCalls+=a.calls;newCalls+=b.calls;}
 uint rng=913u;auto next=[&](){rng=rng*1664525u+1013904223u;return rng;};
 for(int i=0;i<12000;++i){Setup(i,i%3==0,i%4!=0);auto val=[&](){return float(int(next()%129)-64)/16.f;};float2 m(val(),val()),r(val(),val()),c(val(),val());
  switch(i%5){case 0:r=m;c=m;break;case 1:r=m;break;case 2:c=m;break;case 3:c=r;break;default:break;}
  float conflict=float(next()%101)/100.f,coherence=float(next()%101)/100.f,st=float(next()%31)/100.f,ev=float(next()%31)/100.f,s=float(next()%151)/100.f;
  auto a=Run(true,m,r,c,i%7!=0,conflict,coherence,st,ev,s),b=Run(false,m,r,c,i%7!=0,conflict,coherence,st,ev,s);
  Require(Equal(a,b),"motion/support bit mismatch");Require(b.calls<=a.calls,"extra cost work");}
 Extended();
 std::cout<<"differential=12000 mismatches=0 named_failures="<<failures<<" costs="<<oldCalls<<"->"<<newCalls<<'\n';return failures?1:0;
}
'''

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path,required=True);a=p.parse_args();root=a.root.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
 cam=root/'OptiScaler/legacy_motion/motion/CameraFusion_Hlsl.h';flow=root/'OptiScaler/legacy_motion/motion/OpticalFlow_Hlsl.h';ref=root/'tests/fixtures/camera_fuse_s8.hlsl'
 prefix=(root/'tests/smooth_region163_fixture.cpp.in').read_text().split('// @@PRODUCTION_FUNCTIONS@@')[0]
 common='\n'.join(method(flow.read_text(),m) for m in ['float SameSurface(','float LookWeight(']);parts=[]
 for name,src in [('before',ref.read_text()),('after',cam.read_text())]:
  markers=(['bool CameraSameMotion('] if 'bool CameraSameMotion(' in src else [])+['bool CameraExactStatic(','float CameraPhotoCost(','float2 CameraFuse(']
  functions='\n'.join(method(src,m) for m in markers).replace('float difference[16];','++costCalls;float difference[16];',1)
  parts.append('namespace '+name+'{\n'+cpp(functions)+'\n}')
 helper_present='bool CameraSameMotion(' in cam.read_text()
 keys=r'''
void CheckKeys(){
 struct Key{const char* name;float2 a,b;bool want;};
 float tiny=std::numeric_limits<float>::denorm_min(),inf=std::numeric_limits<float>::infinity();
 float nan=std::bit_cast<float>(0x7fc00001u),big=std::numeric_limits<float>::max();
 const Key keys[]={
  {"finite-same",{1,2},{1,2},true},{"zero-x-sign",{0,1},{-0.f,1},false},
  {"zero-y-sign",{1,0},{1,-0.f},false},{"negative-zero-same",{-0.f,-0.f},{-0.f,-0.f},true},
  {"ulp-x",{1,2},{std::nextafter(1.f,2.f),2},false},{"ulp-y",{1,2},{1,std::nextafter(2.f,3.f)},false},
  {"subnormal-same",{tiny,1},{tiny,1},true},{"subnormal-not-zero",{tiny,1},{0,1},false},
  {"largest-finite",{big,-big},{big,-big},true},{"positive-infinity",{inf,1},{inf,1},false},
  {"negative-infinity",{1,-inf},{1,-inf},false},{"same-nan-payload",{nan,1},{nan,1},false}};
 for(const auto&k:keys)if(after::CameraSameMotion(k.a,k.b)!=k.want){std::cerr<<"FAIL key "<<k.name<<'\n';std::exit(1);}
 std::cout<<"key_checks=12 passed\n";
}
''' if helper_present else 'void CheckKeys(){std::cout<<"key_checks=0 S9 helper absent\\n";}\n'
 unit=out/'test.cpp';unit.write_text(prefix+cpp(common)+'\n'+'\n'.join(parts)+'\n'+keys+HARNESS)
 command=['c++','-std=c++20','-O1','-g','-ffp-contract=off','-fsanitize=undefined','-fno-sanitize-recover=all',str(unit),'-o',str(out/'test')]
 build=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(build.stdout+build.stderr);run=None
 if build.returncode==0:
  run=subprocess.run([str(out/'test')],capture_output=True,text=True,timeout=90);(out/'run.log').write_text(run.stdout+run.stderr);print(run.stdout+run.stderr)
 else:print(build.stderr)
 report={'passed':build.returncode==0 and run is not None and run.returncode==0,'compile_exit':build.returncode,'run_exit':None if run is None else run.returncode,'command':command,'source_sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [cam,flow,ref]},'key_helper_present':helper_present,'named_cases':13,'extended_scenarios':19,'differential_trials':12000,'sampler_checks':6,'scope':'Extracted actual HLSL, CPU float32, bilinear/clamp modeled textures; NOT GPU or performance proof.'}
 (out/'results.json').write_text(json.dumps(report,indent=2)+'\n');return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
