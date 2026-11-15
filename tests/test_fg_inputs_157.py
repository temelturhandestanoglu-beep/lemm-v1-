#!/usr/bin/env python3
"""Production FG metadata assignments; CPU contract test, not a rendered-image test."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from test_custom_fg_runtime import block

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    out = p.parse_args().out
    out.mkdir(parents=True, exist_ok=False)
    paths = ['OptiScaler/with_dx12/dx9_with_dx12.cpp',
             'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp',
             'OptiScaler/menu/menu_overlay_dx.cpp',
             'OptiScaler/dlssnr/amd/PresentExperimental.h',
             'OptiScaler/with_dx12/dx11_depth_crossing.h',
             'OptiScaler/framegen/dlssg/DLSSG_Common.cpp']
    texts = [(ROOT / path).read_text() for path in paths]
    builds = []
    for text in texts[:3]:
        a = text.index('FG_Constants constants {};')
        b = text.index('if (usable ||', a)
        builds.append(text[a:b])
    export = re.findall(r'guides->depthReversed = [^;]+;', texts[3])
    snapshot = re.findall(r'lastGuideDepthReversed = preparedGuides.depthReversed;', texts[3])
    post = block(texts[3], '    bool PostUpscale(')
    post_polarity = re.search(r'fi.depthReversed\s*=[^;]+;', post).group()
    # Absence must fail behavior assertions, not produce a compilation error.
    exports = export if export else ['', '']
    if len(exports) != 2:
        raise ValueError('Expected the two public guide export routes')
    capture = block(texts[4], '    ID3D12Resource* Capture(')
    draw = re.search(r'return Draw\(immediate, srv.Get\(\), ([^;]+)\);', capture).group(1)
    dlss = '\n'.join(re.search(r'constData\.' + name + r' = [^;]+;', texts[5]).group()
                     for name in ['depthInverted', 'motionVectorsDilated'])
    cpp = r'''
#include <cstdio>
#include <cstdint>
using UINT=unsigned;
enum FG_Flags {DisplayResolutionMVs=1,InvertedDepth=2};
struct FG_Constants {unsigned flags=0,displayWidth=0,displayHeight=0;};
struct DXGI_SWAP_CHAIN_DESC {struct {unsigned Width=1920,Height=1080;}BufferDesc;};
struct Swap {void GetDesc(DXGI_SWAP_CHAIN_DESC*){}} swap;
struct Guides {bool depthReversed=false;unsigned width=2560,height=1440,outputWidth=3840,outputHeight=2160;};
struct Config{struct B{bool value=false;bool value_or_default(){return value;}}FGXeFGDepthInverted;static Config*Instance(){static Config c;return &c;}};
namespace sl {enum class Boolean {eFalse,eTrue};}
int failures=0,checks=0;
void check(bool v,const char* why){++checks;if(!v){++failures;std::printf("FAIL %s\n",why);}}
bool IsInvertedDepth(FG_Constants c){return c.flags & FG_Flags::InvertedDepth;}
bool IsLowResMV(FG_Constants c){return !(c.flags & FG_Flags::DisplayResolutionMVs);}
void downstream(FG_Constants constants,bool reversed){
 struct {sl::Boolean depthInverted{},motionVectorsDilated{};}constData;
 auto IsInvertedDepth=[&]{return ::IsInvertedDepth(constants);};
 auto IsLowResMV=[&]{return ::IsLowResMV(constants);};
 // @DLSS@
 check(constData.depthInverted==(reversed?sl::Boolean::eTrue:sl::Boolean::eFalse),"ANR depth convention");
 check(constData.motionVectorsDilated==sl::Boolean::eFalse,"ANR must not claim optical flow was dilated");
}
void consume(int route,Guides guides,bool usable=true){
 unsigned width=1920,height=1080;auto*_fgSwapChain=&swap;DXGI_SWAP_CHAIN_DESC desc;
 switch(route){
 // @BUILDERS@
 }
}
int main(){
 // Real depth -> temporary synthetic .5 -> real depth: convention stays fixed.
 // Then exercise the user changing convention at a new guide preparation.
 for(bool reversed:{true,true,true,false,false,true}){
  struct Prepared{bool depthReversed;}preparedGuides{reversed};
  bool lastGuideDepthReversed=false;
  // @SNAPSHOT@
  Config::Instance()->FGXeFGDepthInverted.value=!reversed;
  struct {bool depthReversed=false;}fi;
  // @POST_POLARITY@
  check(fi.depthReversed==reversed,"post upscale must use prepared depth, not a changed setting");
  struct Context{bool lastGuideDepthReversed;}ctx{lastGuideDepthReversed};auto*context=&ctx;
  Guides gs[2];for(int route=0;route<2;++route){auto*guides=&gs[route];
   switch(route){case 0: // @EXPORT0@
    break;case 1: // @EXPORT1@
    break;}
   check(guides->depthReversed==reversed,"prepared convention must survive both exports");
   for(int c=0;c<3;++c)consume(c,*guides);
  }
  // Fixed bridge wire is near=1. Existing PS modes 0/1 copy/invert respectively.
  const bool wantReversed=reversed;const int mode=// @DRAW@
  ;const float z=.8f;const float output=mode==1?1-z:z;
  check((output>.5f)==wantReversed,"bridge near=1 normalization");
 }
 std::printf("%d checks, %d failures; CPU metadata only, no GPU/provider output\n",checks,failures);
 return failures?1:0;
}
'''
    cpp = cpp.replace('#include <cstdint>', '#include <cstdint>\n#include <initializer_list>')
    cpp = cpp.replace('// @DLSS@', dlss)
    cpp = cpp.replace('// @POST_POLARITY@', post_polarity)
    cpp = cpp.replace('// @BUILDERS@', '\n'.join(
        f'case {i}: {{ {body} downstream(constants,guides.depthReversed); ' +
        ('check(constants.displayWidth==guides.outputWidth && constants.displayHeight==guides.outputHeight,"bridge colour display extents independent of guides"); break;}'
         if i == 1 else 'check(constants.displayWidth==guides.width && constants.displayHeight==guides.height,"unchanged route guide extents"); break;}')
        for i, body in enumerate(builds)))
    for key, value in [('SNAPSHOT', '\n'.join(snapshot)), ('EXPORT0', exports[0]),
                       ('EXPORT1', exports[1]), ('DRAW', draw)]:
        cpp = cpp.replace('// @' + key + '@', value)
    source = out / 'inputs.cpp'; source.write_text(cpp)
    command = ['c++', '-std=c++20', '-g', '-O1', '-fsanitize=undefined',
               '-fno-sanitize-recover=all', str(source), '-o', str(out / 'inputs')]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    run = subprocess.run([str(out / 'inputs')], capture_output=True, text=True) if not build.returncode else build
    (out / 'run.log').write_text(run.stdout + run.stderr)
    report = dict(passed=not build.returncode and not run.returncode, gpu_executed=False,
                  provider_executed=False, command=command,
                  source_sha256={p:hashlib.sha256(t.encode()).hexdigest() for p,t in zip(paths,texts)})
    (out / 'results.json').write_text(json.dumps(report, indent=2)+'\n')
    print(run.stdout + run.stderr)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
