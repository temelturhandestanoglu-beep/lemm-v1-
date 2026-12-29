"""Exercise direct, unsaved VRR edits and the real FrameLimit conversion under UBSan."""
from pathlib import Path
import argparse
import subprocess
import re
import hashlib
import json
import tempfile

ROOT = Path(__file__).resolve().parents[2]

HEAD = r"""
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <optional>
#include <string_view>
#define uint64_t unsigned long long // Windows width and type of 0ULL
struct Limit {
    float saved=59.94f;
    Limit& operator=(float v) { saved=v; return *this; }
    float value_or_default()const{return saved;}
};
struct Config {
    Limit FramerateLimit;
    static Config* Instance(){static Config cfg;return &cfg;}
};
enum class FGOutput { Off,XeFG };
struct FG {
    bool IsActive()const{return false;}
    bool IsPaused()const{return false;}
};
struct State {
    FG* currentFG=nullptr;
    FGOutput activeFgOutput=FGOutput::Off;
    float xefgDynamicCapFps=0;
    static State& Instance(){static State s;return s;}
};
enum class LowLatencyMode { None,AntiLag2,AntiLagVk };
namespace InputCommon { LowLatencyMode mode=LowLatencyMode::None; LowLatencyMode active_output(){return mode;} }
namespace ImGui {
    void Text(const char*, float){}
    std::string_view selected="Set as FPS Limit";
    float pending=0.f;
    void SliderFloat(const char*,float* v,float,float,const char*){*v=pending;}
    void Spacing(){}
    void SameLine(float,float){}
    bool Button(const char* label){return std::string_view(label)==selected;}
}
namespace FrameLimit {float targetFps();}
void slider(int refreshRate) {
    float _limitFps=0.f;
    auto config=Config::Instance();
"""
TAIL = r"""
    }
    return 0;
}
int main(int argc,char** argv){
    const auto kind=std::string_view(argv[1]);
    if(kind=="AntiLag2") InputCommon::mode=LowLatencyMode::AntiLag2;
    if(kind=="AntiLagVk") InputCommon::mode=LowLatencyMode::AntiLagVk;
    if(kind=="manual" || kind=="reset" || kind=="passive") {
        ImGui::selected=kind=="manual"?"Apply Limit":kind=="reset"?"Reset Limit":"";
        ImGui::pending=std::strtof(argv[2],nullptr);
        slider(60);
    } else direct(std::atoi(argv[2]));
    auto raw=Config::Instance()->FramerateLimit.value_or_default();
    auto fps=FrameLimit::targetFps();
    std::printf("configured=%.9g fps=%.9g ",raw,fps);
    std::fflush(stdout);
    auto interval=FrameLimit::measure();
    std::printf("interval=%llu\n",(unsigned long long)interval);
    const auto expected=std::strtof(argv[3],nullptr);
    const auto expected_us=static_cast<uint64_t>(std::strtoull(argv[4],nullptr,10));
    return raw!=expected || fps!=expected || interval!=expected_us;
}
"""


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('revision',type=str)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    if not re.fullmatch('[a-f0-9]{40}',args.revision):
        p.error('full source SHA required')
    def source(path):
        return subprocess.check_output(['git','show',args.revision+':OptiScaler/'+path],cwd=ROOT,text=True)
    menu=source('menu/menu_common.cpp')
    frame=source('misc/FrameLimit.cpp')
    slider=menu[menu.index('float fpsSliderMax =', menu.index('_limitFps = config->FramerateLimit.value_or_default()')):menu.index('        if (auto ch = ScopedCollapsingHeader("VRR Frame Cap Calculator")')]
    slider+='\n}\nvoid direct(int refreshRate){float _limitFps=0.f; auto config=Config::Instance();\n'
    first=menu.index('float refreshRateF = static_cast<float>(refreshRate);')
    segment=menu[first:menu.index('\n        }',first)]
    block=frame[frame.index('float FrameLimit::targetFps()'):frame.index('// The limit counts presented frames')]
    block=block.replace('void FrameLimit::sleep(bool fgActive)', 'namespace FrameLimit {uint64_t measure();}\nuint64_t FrameLimit::measure()')
    with tempfile.TemporaryDirectory() as tmp:
        cwd=Path(tmp)
        header=''
        if 'PassStrengthIni::' in block+segment+slider:
            header=source('PassStrengthIni.h')
            (cwd/'PassStrengthIni.h').write_text(header)
        code=('#include "PassStrengthIni.h"\n' if header else '')+HEAD+slider+segment+'\n}\n'+block+'return min_interval_us;\n'+TAIL
        (cwd/'probe.cpp').write_text(code)
        flags=['g++','-std=c++20','-O1','-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all']
        subprocess.run([*flags,'probe.cpp','-o','probe'],cwd=cwd,check=True)
        def digest(text):
            return hashlib.sha256(text.encode()).hexdigest()
        result=dict(source=args.revision,flags=flags,compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
                    initial=59.94,tool=digest(Path(__file__).read_text()),scripted_cpp=digest(code),menu=digest(menu),frame=digest(frame),
                    parser=digest(header) if header else None,cases=[])
        unchanged=('59.94',16683)
        invalid_vrr=[(hz,*unchanged) for hz in ('-2147483648','-3334','-60','-1','0')]
        invalid_manual=[(v,*unchanged) for v in ('-1','0.0001','1e-20','0.009999999','nan','inf','-inf')]
        for kind,cases in [
                ('VRR',invalid_vrr+[('1','1',1000000),('60','58.9',16977),
                                    ('120','115.8',8635),('144','138',7246),('240','223.9',4466)]),
                ('AntiLag2',invalid_vrr+[('60','59',16949),('120','116',8620)]),
                ('AntiLagVk',invalid_vrr+[('60','59',16949),('120','116',8620)]),
                ('manual',invalid_manual+[('0','0',0),('0.01','0.01',100000000),
                                          ('59.94','59.94',16683),('144','144',6944)]),
                ('reset',[('0.0001','0',0),('144','0',0)]),
                ('passive',[('0.0001',*unchanged),('144',*unchanged)])]:
            for value,expected,us in cases:
                r=subprocess.run(['./probe',kind,value,expected,str(us)],cwd=cwd,capture_output=True,text=True)
                result['cases'].append(dict(input=kind,value=value,expected_fps=expected,expected_us=us,
                                            exit=r.returncode,output=r.stdout.strip(),errors=r.stderr.strip()))
        bad=sum(v['exit']!=0 for v in result['cases'])
        result['failures']=bad
        args.out.write_text(json.dumps(result,indent=2)+'\n')
        print(args.revision,'failed',bad,'of',len(result['cases']))
        return int(bad!=0)


if __name__=='__main__':
    raise SystemExit(main())
