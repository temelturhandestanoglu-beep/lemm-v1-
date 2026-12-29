"""Catch accepted FPS values that exceed the production 32-bit interval or wrap after FG multiplication."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

from fg_three223 import caps, cut, digest, dump, function, revisions, text

FILES=('PassStrengthIni.h','Config.cpp','low_latency/input/input_common.cpp',
       'low_latency/low_latency_tech/ll_fps_limiter.cpp','low_latency/low_latency_tech/ll_fps_limiter.h',
       'hooks/Reflex_Hooks.cpp','misc/FrameLimit.cpp')


def source(root):
    project=root/'OptiScaler'
    input_code=text(project/'low_latency/input/input_common.cpp')
    config=text(project/'Config.cpp')
    assert 'FramerateLimit.set_from_config(readFloat("Framerate", "FramerateLimit"))' in config
    assert 'section == "Framerate" && key == "FramerateLimit"' in config
    native=cut(input_code,'limits_fps = InputXeLL::LimitFps(fpsLimit', '\n')
    reflex=cut(text(project/'hooks/Reflex_Hooks.cpp'),'void ReflexHooks::setFPSLimit(float fps)',
               '    if (_lastSleepDev != nullptr)')
    setup=caps(root,None).split('int main(){')[0].replace('    FG* current;',
          '    FG* current; FG*& currentFG=current; float xefgDynamicCapFps=0;')
    return '#include <cassert>\n#include <stdexcept>\n#include "OptiScaler/PassStrengthIni.h"\n'+setup+r"""
struct Config {
    std::string token;
    std::optional<std::string> readString(std::string section,std::string key){
        assert(section=="Framerate" && key=="FramerateLimit");return token;
    }
    struct {
        std::optional<float> loaded;
        void set_from_config(std::optional<float> f){loaded=f;}
        float value_or_default(){return loaded.value_or(0.f);}
    } FramerateLimit;
    static Config* Instance(){static Config cfg;return &cfg;}
    std::optional<float> readFloat(std::string,std::string);
    void load(){
"""+cut(config,'FramerateLimit.set_from_config(readFloat("Framerate", "FramerateLimit"))','\n')+r"""
    }
};
struct FrameLimit {static float targetFps();};
"""+function(config,'static inline bool isFloat(')+function(config,'std::optional<float> Config::readFloat(')+function(
    text(project/'misc/FrameLimit.cpp'),'float FrameLimit::targetFps()')+r"""
namespace InputXeLL { uint32_t LimitFps(uint32_t us){return us;} }
uint32_t native(float fpsLimit){
    uint32_t limits_fps;
"""+native+r"""
    return limits_fps;
}
uint32_t _minimumIntervalUs=0;
#define LOG_INFO(...) ((void)0)
"""+reflex.replace('ReflexHooks::','')+r"""
}
int main(int argc,char** argv){
    assert(argc==4);
    std::string route=argv[1];
    auto* cfg=Config::Instance();
    cfg->token=argv[2];cfg->load();
    auto fps=cfg->FramerateLimit.loaded;
    auto multiplier=unsigned(std::stoi(argv[3]));
    if(!fps){assert(FrameLimit::targetFps()==0);puts("rejected");return 0;}
    FG fg{false,multiplier-1};
    auto& s=State::Instance();
    s.current=&fg;s.activeFgOutput=FGOutput::Other;
    activeOutput=LowLatencyMode::FpsLimiter;
    assert(FrameLimit::targetFps()==*fps);
    fps=FrameLimit::targetFps();
    printf("accepted %.9g ",*fps);fflush(stdout);
    uint32_t observed;
    if(route=="own")observed=target(true,*fps);
    else if(route=="native")observed=native(*fps);
    else {setFPSLimit(*fps);observed=_minimumIntervalUs;}
    const double expected=*fps>0?std::round(1'000'000 / *fps)*double(multiplier):0;
    printf("us=%u expected=%.0f\n",observed,expected);
    return observed!=expected;
}
"""


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision',help='full candidate SHA')
    parser.add_argument('output',type=Path)
    parser.add_argument('--cxx',choices=('g++','clang++'),default='g++')
    args=parser.parse_args()
    rev=revisions(args.revision)[-1]
    flags=[args.cxx,'-std=c++20','-O1','-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all']
    # The output captures both nonzero sanitizer exits and unsigned wrap (defined but wrong).
    cases=[('own','0,0001',1),('own','0.0001',1),('own','0,001',5),('own','0,001',8),
           ('native','0,0001',1),('reflex','0.0001',1),('own','5.4210112e-14',8)]
    controls=[(r,fps,8 if r=='own' else 1) for r in ('own','native','reflex')
              for fps in ('0','0,01','60','144','59,94','59.94')]
    result={'revision':rev,'script_sha256':digest(Path(__file__)),'flags':flags,
            'compiler':subprocess.check_output([args.cxx,'--version'],text=True).splitlines()[0],'rows':[]}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for file in FILES:
            path=root/'OptiScaler'/file
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(subprocess.check_output(['git','show',rev+':OptiScaler/'+file]))
        code=source(root)
        result['source_sha256']=hashlib.sha256(code.encode()).hexdigest()
        result['parser_sha256']=digest(root/'OptiScaler/PassStrengthIni.h')
        (root/'probe.cpp').write_text(code,encoding='utf8')
        subprocess.run([*flags,'probe.cpp','-o','probe'],cwd=root,check=True)
        result['exe_sha256']=digest(root/'probe')
        for route,fps,x in cases+controls:
            proc=subprocess.run(['./probe',route,fps,str(x)],cwd=root,capture_output=True,text=True,timeout=10)
            out=proc.stdout.strip()
            ok=proc.returncode==0 and not proc.stderr and (out=='rejected' if (route,fps,x) in cases
                                                           else out.startswith('accepted ') and 'expected=' in out)
            result['rows'].append({'route':route,'fps':fps,'multiplier':x,'exit':proc.returncode,
                                   'observed':out,'stderr':proc.stderr.strip(),'ok':ok})
    result['errors']=sum(not row['ok'] for row in result['rows'])
    dump(args.output,result)
    print(rev,len(result['rows']),'checks,',result['errors'],'errors')
    return int(result['errors']>0)


if __name__=='__main__':
    raise SystemExit(main())
