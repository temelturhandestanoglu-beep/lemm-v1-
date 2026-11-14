"""Synthetic multi-object motion benchmark of the extracted production guide shader.

Executes the actual HLSL function body and host constants using the existing C++
CPU texture primitives. Default: production must preserve baseline arithmetic and
continuous-surface correctness; unresolved silhouette error is reported honestly.
--candidate runs strict improvement plus nonregression gates against the separately
saved experiment. Geometry and true surface motion are specified independently.
This measures guide endpoint error, not generated-image ghosting or GPU performance.
"""
import argparse
import ast
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCENES = r'''
#include <cstring>
#include <string>
struct Surface {
 int id; float x0,y0,x1,y1,nearValue; float2 movement;
 float depthDx=0,depthDy=0; float2 motionDx{},motionDy{};
 float depthDxx=0,depthDyy=0,diagonalCut=-1;
 bool Contains(float x,float y) const {return x>=x0&&x<x1&&y>=y0&&y<y1&&(diagonalCut<0||x+y<diagonalCut);}
 float Depth(float x,float y) const {return nearValue+depthDx*x+depthDy*y+depthDxx*x*x+depthDyy*y*y;}
 float2 Motion(float x,float y) const {return movement+motionDx*x+motionDy*y;}
};
struct Scene {
 std::string name; uint rw=37,rh=23,ow=95,oh=59; bool real=true,target=true;
 bool boundaryMustImprove=true,flatInterior=true; std::vector<Surface> surfaces;
};
Surface Back(float2 motion={-3,1}) {return {0,-10000,-10000,10000,10000,.18f,motion};}
const Surface& Current(const Scene& s,float x,float y) {
 const Surface* found=&s.surfaces[0]; float best=-1;
 for(const auto& o:s.surfaces)if(o.Contains(x,y)&&o.Depth(x,y)>=best){found=&o;best=o.Depth(x,y);}
 return *found;
}
int Previous(const Scene& s,float x,float y) {
 if(x<0||y<0||x>=s.rw||y>=s.rh)return -1;
 const Surface* found=nullptr;float best=-1;
 for(const auto& o:s.surfaces){
  // Visibility fixtures use rigid translations. Slope fixtures have one plane,
  // so there is no inter-object visibility assertion dependent on this inverse.
  float2 d=o.movement;
  if(o.Contains(x-d.x,y-d.y)&&o.Depth(x-d.x,y-d.y)>=best){found=&o;best=o.Depth(x-d.x,y-d.y);}
 }
 return found?found->id:-1;
}
struct Error {
 double before=0,after=0,maximum=0,beforeMaximum=0; unsigned count=0,worse=0;
 void Add(float2 b,float2 n,float2 truth){
  double eb=std::hypot(b.x-truth.x,b.y-truth.y),en=std::hypot(n.x-truth.x,n.y-truth.y);
  before+=eb;after+=en;maximum=std::max(maximum,en);beforeMaximum=std::max(beforeMaximum,eb);++count;if(en>eb+1e-4)++worse;
 }
 double B()const{return count?before/count:0;}double N()const{return count?after/count:0;}
};
void PrintError(const char* key,const Error& e) {
 std::printf("\"%s\":{\"count\":%u,\"baseline_epe\":%.9g,\"actual_shader_epe\":%.9g,\"baseline_max_epe\":%.9g,\"new_max_epe\":%.9g,\"worse_pixels\":%u}",key,e.count,e.B(),e.N(),e.beforeMaximum,e.maximum,e.worse);
}
std::vector<float2> Run(const Scene& s,bool reversed) {
 Setup({s.ow,s.oh,s.rw,s.rh,s.target,s.real,reversed});
 for(uint y=0;y<M.h;++y)for(uint x=0;x<M.w;++x){
  // Padding deliberately contains an unrelated surface; it is not source data.
  if(x>=s.rw||y>=s.rh){M.data[y*M.w+x]={173,-129};D.data[y*D.w+x]=.99f;continue;}
  const auto& object=Current(s,x,y);float z=object.Depth(x,y);
  M.data[y*M.w+x]=object.Motion(x,y);D.data[y*D.w+x]=s.real?(reversed?z:1-z):.5f;
 }
 auto inputMotion=M.data;auto inputDepth=D.data;
 Dispatch(true);
 Check(std::memcmp(inputMotion.data(),M.data.data(),M.data.size()*sizeof(float2))==0,"NR source motion changed");
 Check(std::memcmp(inputDepth.data(),D.data.data(),D.data.size()*sizeof(float))==0,"NR source depth changed");
 Check(invalidReads==0&&invalidWrites==0,"padded thread or donor escaped resource bounds");
 Error silhouette,interior,visible,notVisible;unsigned disoccluded=0,outside=0;
 for(uint y=0;y<s.oh;++y)for(uint x=0;x<s.ow;++x){
  float2 uv=min((float2(float(x),float(y))+.5f)*inv*scale,limit);
  int ax=std::clamp(int(uv.x*source.x),0,int(s.rw)-1),ay=std::clamp(int(uv.y*source.y),0,int(s.rh)-1);
  const auto& object=Current(s,ax,ay);
  // The point-depth cell chooses the visible surface, independently of shader
  // weights. Within that surface a continuous affine field has analytic truth.
  float sx=std::clamp(uv.x*source.x-.5f,0.f,float(s.rw-1));
  float sy=std::clamp(uv.y*source.y-.5f,0.f,float(s.rh-1));
  float2 truth=object.Motion(sx,sy)*gain;
  float2 old=M.SampleLevel(smp,uv,0)*gain,n=OM.data[y*s.ow+x];
  Check(std::isfinite(n.x)&&std::isfinite(n.y),"nonfinite output motion");
  Check(OD.data[y*s.ow+x]==D.data[ay*D.w+ax],"point depth differs from baseline");
  int lx=int(std::floor(uv.x*source.x-.5f)),ly=int(std::floor(uv.y*source.y-.5f));
  bool edge=false;
  for(int j=0;j<2;++j)for(int i=0;i<2;++i){
   int qx=std::clamp(lx+i,0,int(s.rw)-1),qy=std::clamp(ly+j,0,int(s.rh)-1);
   edge|=Current(s,qx,qy).id!=object.id;
  }
  (edge?silhouette:interior).Add(old,n,truth);
  float2 motion=object.Motion(sx,sy);float qx=sx+motion.x,qy=sy+motion.y;
  int prev=Previous(s,qx,qy);
  bool hasCorrespondence=prev==object.id;
  (hasCorrespondence?visible:notVisible).Add(old,n,truth);
  if(!hasCorrespondence){if(prev<0)++outside;else ++disoccluded;}
  if(!candidateMode||!s.real||!s.target||(s.rw==s.ow&&s.rh==s.oh))
   Check(n.x==old.x&&n.y==old.y,"excluded branch changed baseline");
 }
 if(candidateMode&&s.boundaryMustImprove&&silhouette.count){
  Check(silhouette.B()>.1,"fixture lacks an actual silhouette challenge");
  Check(silhouette.N()<silhouette.B()*.1,"separated-surface silhouette EPE not reduced by 90 percent");
 }
 if(s.flatInterior)Check(interior.maximum<1e-4,"flat surface interior regressed");
 // A correct affine motion field on one smooth surface has a separate oracle.
 // These are release-blocking regressions, not expected failures hidden in metrics.
 if(s.name=="sloped_depth_affine_motion"||s.name=="curved_depth_affine_motion"){
  Check(interior.N()<=interior.B()+1e-4,"continuous surface mean motion error regressed");
  Check(interior.maximum<=interior.beforeMaximum+2e-4,"continuous surface worst motion error regressed");
 }
 if(s.name=="disocclusion")Check(disoccluded>0,"fixture failed to produce explicit hidden correspondences");
 std::printf("METRIC {\"scene\":\"%s\",\"reversed\":%s,\"surface_enabled\":%s,",s.name.c_str(),reversed?"true":"false",pad.x>.5?"true":"false");
 PrintError("silhouette",silhouette);std::printf(",");PrintError("interior",interior);std::printf(",");
 PrintError("visible_correspondence",visible);std::printf(",");PrintError("no_correspondence",notVisible);
 std::printf(",\"disoccluded_pixels\":%u,\"outside_previous_frame_pixels\":%u,\"oracle\":\"point-depth-selected surface, analytic motion\"}\n",disoccluded,outside);
 return OM.data;
}
int main(){
 std::vector<Scene> scenes;
 Scene opposing{"opposing_silhouette"};opposing.surfaces={Back({-8,-2}),{1,0,-1,18,30,.82f,{12,3}}};scenes.push_back(opposing);
 Scene poles{"thin_poles"};poles.surfaces={Back(),{1,9,-1,10,30,.86f,{9,-3}},{2,23,-1,24,30,.75f,{-11,4}}};scenes.push_back(poles);
 Scene crossing{"crossing_objects"};crossing.surfaces={Back(),{1,5,3,23,18,.53f,{8,-2}},{2,16,8,33,22,.86f,{-7,3}},{3,11,11,15,16,.95f,{2,-5}}};scenes.push_back(crossing);
 Scene pan{"camera_pan_uniform"};pan.boundaryMustImprove=false;pan.surfaces={Back({-4,2}),{1,7,2,25,20,.82f,{-4,2}}};scenes.push_back(pan);
 Scene parallax{"camera_parallax"};parallax.surfaces={Back({-2,1}),{1,4,2,13,21,.83f,{-12,6}},{2,23,4,34,18,.60f,{-6,3}}};scenes.push_back(parallax);
 Scene reveal{"disocclusion"};reveal.surfaces={Back({0,0}),{1,8,2,19,21,.86f,{10,0}},{2,25,3,33,19,.62f,{-7,0}}};scenes.push_back(reveal);
 Scene slope{"sloped_depth_affine_motion"};slope.boundaryMustImprove=false;slope.flatInterior=false;
 Surface plane=Back({-3,1});plane.nearValue=.14f;plane.depthDx=.018f;plane.depthDy=.002f;plane.motionDx={.45f,-.2f};plane.motionDy={.15f,.3f};slope.surfaces={plane};scenes.push_back(slope);
 Scene curved=slope;curved.name="curved_depth_affine_motion";curved.surfaces[0].depthDx=.001f;curved.surfaces[0].depthDy=.001f;
 curved.surfaces[0].depthDxx=.00035f;curved.surfaces[0].depthDyy=.0002f;scenes.push_back(curved);
 Scene diagonal=opposing;diagonal.name="diagonal_silhouette";diagonal.surfaces[1].x1=40;diagonal.surfaces[1].diagonalCut=32.5f;scenes.push_back(diagonal);
 Scene ambiguous=opposing;ambiguous.name="same_depth_different_objects";ambiguous.boundaryMustImprove=false;ambiguous.surfaces[1].nearValue=ambiguous.surfaces[0].nearValue;scenes.push_back(ambiguous);
 Scene missing=opposing;missing.name="no_real_depth";missing.real=false;missing.boundaryMustImprove=false;scenes.push_back(missing);
 Scene native=opposing;native.name="native_1x";native.ow=native.rw;native.oh=native.rh;native.boundaryMustImprove=false;scenes.push_back(native);
 Scene inplace=opposing;inplace.name="inplace_nr_path";inplace.target=false;inplace.boundaryMustImprove=false;scenes.push_back(inplace);
 for(const auto& s:scenes){
  auto normal=Run(s,false),reverse=Run(s,true);
  Check(normal.size()==reverse.size(),"depth polarity result extent changed");
  for(size_t i=0;i<normal.size();++i)
   Check(std::hypot(normal[i].x-reverse[i].x,normal[i].y-reverse[i].y)<2e-4,"forward/reversed polarity changed physical motion");
 }
 std::printf("CHECKS %d %d\n",checks,failures);return failures?1:0;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, nargs='?',
                        const=ROOT/'docs/experiments/fg-depth-weighted157.hlsl',
                        help='Evaluate saved experimental HLSL with strict quality gates, not production.')
    parser.add_argument('--candidate-constants', type=Path,
                        help='Exact experiment host-constant block; defaults beside candidate as *-constants.inc.')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    production = (ROOT/'OptiScaler/dlssnr/amd/LegacyFsrStage.cpp').read_text()
    start = production.index('        const float w = float(in.width)', production.index('    void Guides('))
    constants = production[start:production.index('        ID3D12DescriptorHeap* heaps[]', start)]
    if args.candidate:
        shader_path = args.candidate.resolve()
        shader = shader_path.read_text()
        constants_path = (args.candidate_constants or shader_path.with_name(shader_path.stem+'-constants.inc')).resolve()
        constants = constants_path.read_text()
    else:
        if args.candidate_constants:
            parser.error('--candidate-constants requires --candidate')
        shader_path = ROOT/'OptiScaler/dlssnr/amd/LegacyFsrStage.cpp'
        constants_path = shader_path
        section = production[production.index('        // scale = render/display, limit ='):]
        section = section[section.index('const char* cs ='):section.index('        if (FAILED(D3DCompile')]
        raw = re.search(r'R"shader\((.*?)\)shader"', section, re.S)
        shader = raw.group(1) if raw else ''.join(ast.literal_eval(s) for s in re.findall(r'"(?:[^"\\]|\\.)*"', section))
    body = shader[shader.index('};')+2:]
    body = re.sub(r'\[numthreads\([^]]+\)\]|\[unroll\]', '', body)
    body = body.replace(':SV_DispatchThreadID', '').replace(': SV_DispatchThreadID', '').replace('void main(', 'void Guide(')
    fixture = (ROOT/'tests/fg_surface_resample_fixture.cpp.in').read_text()
    # Reuse existing CPU sampling/vector primitives, not the existing simple cases.
    unit = fixture[:fixture.index('int main(){')]
    unit = unit.replace('// @SHADER@', body).replace('// @CONSTANTS@', constants)
    unit += '\nconstexpr bool candidateMode = '+('true' if args.candidate else 'false')+';\n'+SCENES
    (args.out/'scenes.cpp').write_text(unit)
    (args.out/'guide.hlsl').write_text(shader)
    commands = []
    def run(name, command):
        result = subprocess.run(list(map(str, command)), capture_output=True, text=True)
        (args.out/(name+'.log')).write_text(result.stdout+result.stderr)
        commands.append({'name':name,'command':list(map(str,command)),'exit_code':result.returncode})
        return result
    compile_result = run('compile', ['c++','-std=c++20','-O1','-fsanitize=undefined','-fno-sanitize-recover=all',args.out/'scenes.cpp','-o',args.out/'scenes'])
    metrics = []
    execution = None
    if compile_result.returncode == 0:
        execution = run('scenes', [args.out/'scenes'])
        metrics = [json.loads(line[7:]) for line in execution.stdout.splitlines() if line.startswith('METRIC ')]
    limitations = []
    for item in metrics:
        name = item['scene']
        if name in ('sloped_depth_affine_motion', 'curved_depth_affine_motion') and item['interior']['worse_pixels']:
            limitations.append({'scene':name,'reversed':item['reversed'],'status':'regression_observed',
                                'meaning':'Depth weighting biases a valid continuous affine field; no blanket interior quality claim.',
                                'metrics':item['interior']})
        if name in ('same_depth_different_objects','no_real_depth'):
            limitations.append({'scene':name,'reversed':item['reversed'],'status':'unresolved_ambiguity',
                                'meaning':'No depth evidence separates these moving surfaces; baseline preservation is not an artifact fix.',
                                'metrics':item['silhouette']})
        elif not args.candidate and item['silhouette']['actual_shader_epe'] > 1e-4:
            limitations.append({'scene':name,'reversed':item['reversed'],'status':'unresolved_boundary_error',
                                'meaning':'Production preserves existing behavior; baseline resampling still mixes independently moving surfaces.',
                                'metrics':item['silhouette']})
        if item['no_correspondence']['count']:
            item['no_correspondence']['interpretation'] = 'Geometry defines motion but a source endpoint is hidden/outside; accurate guide motion does not reconstruct missing color.'
    passed = compile_result.returncode == 0 and execution is not None and execution.returncode == 0 and len(metrics)==26
    result = {'passed':passed,'mode':'candidate_strict' if args.candidate else 'production_preservation',
              'evidence':'actual shader body and actual matching host constants, CPU texture emulation',
              'shader_source':str(shader_path),'constants_source':str(constants_path),
              'gpu_executed':False,'runtime_sm5_compiled':False,'anr_or_xefg_generated_images_evaluated':False,
              'scope':'motion guide endpoint error in output pixels; geometry independent of resampling weights',
              'shader_sha256':hashlib.sha256(shader.encode()).hexdigest(),
              'constants_sha256':hashlib.sha256(constants.encode()).hexdigest(),
              'candidate_id':hashlib.sha256((shader+'\n'+constants).encode()).hexdigest() if args.candidate else None,
              'commands':commands,'scenes':metrics,'limitations':limitations}
    (args.out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    if compile_result.returncode:
        print(compile_result.stdout+compile_result.stderr)
    if execution:
        for line in execution.stdout.splitlines():
            if line.startswith(('FAIL ', 'CHECKS ')):
                print(line)
        if execution.stderr:
            print(execution.stderr)
    print(json.dumps({'passed':passed,'mode':result['mode'],'cases':len(metrics),
                      'regressions':sum(x['status']=='regression_observed' for x in limitations),
                      'unresolved':sum(x['status'].startswith('unresolved') for x in limitations),
                      'results':str(args.out/'results.json')},indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
