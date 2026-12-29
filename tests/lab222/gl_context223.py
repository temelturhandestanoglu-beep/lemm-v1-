"""GL-X64-01 host control-flow regression. No WGL context or physical GPU.

python3 -IB tests/lab222/gl_context223.py
python3 -IB tests/lab222/gl_context223.py --source /tmp/old/menu_overlay_gl.cpp

Build the complete overlay source, omitting only its includes. Run each scenario
in a new process. Instrument entry into the renderer, without inducing a crash.
Exit 1 on behavioral failure. Compilation/sanitizer/harness errors are fatal.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

MENU = Path(__file__).resolve().parents[2] / 'OptiScaler/menu'
STUB = r'''
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <string>
#include <string_view>
#include <cstdio>

#define WINAPI
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
#define LOG_FUNC(...) ((void)0)
using HWND = uintptr_t;
namespace MenuOverlayGl {
    bool NeedsContext(HWND);
    void Setup(HWND,uint32_t);
    bool Frame();
    void Draw(uint32_t);
}
struct Config {
    struct { bool enabled=true; bool value_or_default() const { return enabled; } } OverlayMenu;
    static Config* Instance(){ static Config c; return &c; }
};
namespace fake {
    bool proc=true, ready=true, content=true, visible=false;
    const char *version="1.1.0";
    HWND hwnd=0;
    std::string glsl="none";
    int resolves=0, queries=0, init=0, cleanup=0, attempts=0, teardown=0, frames=0;
    int render=0, newframe=0, draw=0, events=0, invalid=0;
    const unsigned char *get(unsigned code){
        ++queries;
        if(code!=0x1F02) ++invalid;
        return reinterpret_cast<const unsigned char*>(version);
    }
}
namespace GLHooks {
    auto GetProc(const char* name) {
        ++fake::resolves;
        if(std::strcmp(name,"glGetString")) ++fake::invalid;
        return fake::proc ? &fake::get : nullptr;
    }
}
namespace MenuCommon {
    HWND Handle(){return fake::hwnd;}
    bool IsInited(){return fake::hwnd!=0;}
    bool IsVisible(){return fake::visible;}
    void Init(HWND h,bool uwp){
        if(!h || uwp || IsInited()) ++fake::invalid;
        ++fake::init; fake::hwnd=h;
    }
    void Shutdown(){++fake::cleanup; fake::hwnd=0;}
    bool RenderMenu(){++fake::frames; return fake::content;}
}
namespace MenuOverlayBase {
    HWND Handle(); bool IsInited(); bool IsVisible();
    void Init(HWND,bool); void Shutdown(); bool RenderMenu();
}
namespace LemmyBench222 {
    struct Meter {bool Active(){return true;}} meter;
    void GamePresent(HWND h,int code){if(!h || code!=4) ++fake::invalid; ++fake::events;}
}
struct DrawData {int CmdListsCount=1, TotalVtxCount=12;};
namespace ImGui {
    void Render(){++fake::render;}
    DrawData* GetDrawData(){static DrawData d; return &d;}
}
bool ImGui_ImplOpenGL3_Init(const char* shader) {
    ++fake::attempts;
    fake::glsl=shader ? shader : "null";
    if(!shader || !MenuCommon::IsInited()) ++fake::invalid;
    return fake::ready;
}
void ImGui_ImplOpenGL3_Shutdown(){++fake::teardown;}
void ImGui_ImplOpenGL3_NewFrame(){++fake::newframe;}
void ImGui_ImplOpenGL3_RenderDrawData(DrawData* data){
    if(data!=ImGui::GetDrawData()) ++fake::invalid;
    ++fake::draw;
}
'''

TEST = r'''
static bool present(HWND h,uint32_t generation) {
    if(MenuOverlayGl::NeedsContext(h)) MenuOverlayGl::Setup(h,generation);
    const bool have=MenuOverlayGl::Frame();
    if(have) MenuOverlayGl::Draw(generation);
    return have;
}

int main(int argc,char **argv) {
    if(argc!=2) return 2;
    using namespace fake;
    std::string name=argv[1];
    bool ok=true;
    auto check=[&](bool pass){if(!pass) ok=false;};
    auto &enabled=Config::Instance()->OverlayMenu.enabled;
    if(name=="gdi" || name=="gdi-init-fail" || name=="gl15") {
        version=name=="gl15" ? "1.5 Mesa" : "1.1.0";
        ready=name!="gdi-init-fail";
        for(int i=0;i<8;++i) check(!present(10,1));
        check(!present(20,1));
        enabled=false; check(!present(20,1)); enabled=true;
        check(!present(20,1));
        check(queries==1 && resolves==1 && init==0 && attempts==0 && draw==0 && frames==0 && events==0);
    } else if(name=="recover") {
        check(!present(10,1));
        check(init==0 && attempts==0 && queries==1);
        version="3.3.0";
        check(present(10,2));
        check(queries==2 && init==1 && attempts==1 && glsl=="#version 130" && draw==1);
    } else if(name=="disabled") {
        enabled=false;
        for(int i=0;i<3;++i) check(!present(10,1));
        check(resolves==0 && init==0 && attempts==0 && draw==0);
        enabled=true; version="2.1 Mesa";
        check(present(10,1));
        enabled=false; check(!present(10,1)); check(draw==1 && frames==1);
        enabled=true; check(present(10,1));
        check(attempts==1 && draw==2 && frames==2);
    } else if(name=="window") {
        version="3.0";
        check(present(10,1)); check(present(20,1)); check(present(20,1));
        check(hwnd==20 && teardown==1 && cleanup==1 && attempts==2 && init==2 && draw==3);
    } else if(name=="generation") {
        version="4.6 Vendor";
        check(present(10,1));
        version="1.1.0";
        check(present(10,2)); // CPU has data, Draw must discard stale renderer objects.
        check(draw==1 && newframe==1);
        check(!present(10,2)); check(!present(10,2));
        check(teardown==0 && cleanup==1 && attempts==1 && queries==2 && draw==1);
        version="2.1 Mesa";
        check(present(10,3));
        check(queries==3 && attempts==2 && teardown==0 && draw==2 && glsl=="#version 120");
    } else if(name=="retry") {
        version="3.2 Mesa"; ready=false;
        check(!present(10,1)); check(attempts==1 && draw==0);
        ready=true; check(present(10,1)); check(attempts==2 && draw==1);
    } else {
        if(name=="gl20") version="2.0";
        else if(name=="gl21") version="2.1.0 Mesa";
        else if(name=="gl30") version="3.0";
        else if(name=="gl46") version="4.6.0 Vendor";
        else if(name=="unknown") version=nullptr;
        else if(name=="no_proc") proc=false;
        else if(name=="es") version="OpenGL ES 3.2 Vendor";
        else return 2;
        content=false; check(!present(10,1)); check(draw==0 && render==0);
        content=true; visible=true; check(present(10,1));
        visible=false; check(present(10,1));
        check(glsl==((name=="gl30" || name=="gl46") ? "#version 130" : "#version 120"));
        check(resolves==1 && queries==int(proc) && attempts==1 && init==1 && render==2 && draw==2 && frames==3);
    }
    check(invalid==0 && draw==newframe);
    std::cout << resolves << " " << queries << " " << init << " " << cleanup << " " << attempts
              << " " << teardown << " " << render << " " << newframe << " " << draw << " " << invalid
              << " " << glsl << "\n";
    return ok ? 0 : 1;
}
'''
CASES = 'gdi gdi-init-fail gl15 recover disabled window generation retry gl20 gl21 gl30 gl46 unknown no_proc es'.split()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, default=MENU/'menu_overlay_gl.cpp')
    p.add_argument('--base', type=Path, default=MENU/'menu_overlay_base.cpp')
    p.add_argument('--cxx', default=os.environ.get('CXX', 'g++'))
    args = p.parse_args()
    raw, base = args.source.read_bytes(), args.base.read_bytes()
    overlay = re.sub(r'^#include[^\n]*', '', raw.decode('utf-8-sig'), flags=re.M)
    # Retain production menu configuration checks around MenuCommon calls.
    body = base.decode('utf-8-sig')
    base_part = '\n'.join(body[body.index(start):body.index(stop)] for start, stop in (
        ('HWND MenuOverlayBase::Handle', 'void MenuOverlayBase::Dx11Ready'),
        ('bool MenuOverlayBase::IsInited', 'void MenuOverlayBase::Present'),
        ('void MenuOverlayBase::Shutdown', 'void MenuOverlayBase::HideMenu')))
    code = '\n'.join([STUB, base_part, overlay, TEST]).encode()
    flags = ['-std=c++20', '-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
             '-fno-omit-frame-pointer', '-no-pie']
    env = dict(os.environ, ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1')
    rows = {}
    with tempfile.TemporaryDirectory() as folder:
        src = Path(folder)/'test.cpp'
        exe = Path(folder)/'test'
        src.write_bytes(code)
        subprocess.run([args.cxx, *flags, str(src), '-o', str(exe)], check=True)
        for name in CASES:
            proc = subprocess.run([str(exe), name], env=env, capture_output=True, text=True, timeout=10)
            if proc.returncode not in (0, 1) or proc.stderr:
                raise RuntimeError(f'{name} exited {proc.returncode} {proc.stderr}')
            values = proc.stdout.rstrip().split(' ', 10)
            fields = 'resolves queries init cleanup attempts teardown render newframe draw invalid'.split()
            row = dict(zip(fields, map(int, values[:-1]), strict=True))
            rows[name] = dict(row, glsl=values[-1], passed=proc.returncode==0)
    failed = [k for k, v in rows.items() if not v['passed']]
    print(json.dumps(dict(scope='Linux mock GL and renderer, no WGL', source=digest(raw), base=digest(base),
                          unit=digest(code), compiler=subprocess.check_output(
                              [args.cxx, '--version'], text=True).splitlines()[0],
                          flags=flags, cases=rows, failed=failed), indent=2))
    return int(bool(failed))


if __name__ == '__main__':
    raise SystemExit(main())
