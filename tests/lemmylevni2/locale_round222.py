"""Host locale vs actual SimpleIni / Config and Mochizuki ABI. Run from the source root."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

root = Path.cwd()
sys.path.insert(0, str(root / "tests/lemmylevni2"))
from profile218 import backend, opti, src

# Each run has a separate host executable and shared library, both using the shared CRT.
# profile218 extracts the original reader, writer, pass picker and runtime fields.
library = r"""
#include <locale>
#include <clocale>
#ifdef _WIN32
#define API_EXPORT __declspec(dllexport)
#else
#define API_EXPORT
#endif
extern "C" API_EXPORT int Round222(int write, int comma_c, int comma_cpp) {
    if ((std::localeconv()->decimal_point[0]==',') != bool(comma_c) ||
        (std::use_facet<std::numpunct<char>>(std::locale()).decimal_point()==',') != bool(comma_cpp))
        return 2; // Do not infer a failure from a host locale which never reached the library.
    int errors=0;
    for(unsigned n : {125u,200u,260u}) {
        const float expected=n==125 ? 1.25f : n==260 ? 2.6f : 2.f;
        const auto path=std::to_string(n)+".ini";
        ini.Reset();
        if(write) {
            if(ini.LoadData("[DlssNr]\nMochizukiRenoPassesMode=1\nMochizukiRenoFastUseExtrapolation=false\n")<0) return 2;
        } else if (ini.LoadFile(path.c_str())<0) return 2;
        Config cfg;
        cfg.Load();
        if (PassMode217(&cfg)!=1) return 2;
        if(write) {
#ifdef PASS_MEMORY
            cfg.EditPassStrength(expected);
#else
            cfg.MochizukiRenoFastStrength=expected;
#endif
            cfg.Save();
            if (ini.SaveFile(path.c_str())<0) return 2;
        }
        MochizukiNrControls controls{};
        Fill(cfg,controls);
        if(controls.reno_fast_sade!=3u) return 2;
        const bool ok=controls.reno_fast_strength==expected;
        std::cout<<(ok?"PASS":"FAIL")<<" Sade="<<expected<<" INI="
                 <<ini.GetValue("DlssNr","MochizukiRenoFastStrength","missing")
                 <<" ABI="<<controls.reno_fast_strength<<"\n";
        errors+=!ok;
    }
    return errors ? 1 : 0;
}
"""
driver = r"""
#include <clocale>
#include <iostream>
#include <locale>
#include <string>
#ifdef _WIN32
extern "C" __declspec(dllimport) int Round222(int,int,int);
const char* tr="tr-TR";
const char* en="en-US";
#else
extern "C" int Round222(int,int,int);
const char* tr="tr_TR.utf8";
const char* en="en_US.utf8";
#endif
int main(int argc,char** argv) {
    if (argc!=3) return 2;
    const std::string mode=argv[2];
    const bool turkish=mode=="C-tr" || mode=="CPP-tr";
    const char* name=turkish ? tr : mode=="C" ? "C" : en;
    try {
        std::locale::global(std::locale::classic());
        if(mode.starts_with("CPP-")) std::locale::global(std::locale(name));
        else if(!std::setlocale(LC_NUMERIC,name)) return 2;
    } catch(const std::exception& error) {std::cerr<<error.what()<<"\n";return 2;}
    std::cout<<argv[1]<<" host="<<mode<<" C="<<std::setlocale(LC_NUMERIC,nullptr)
             <<" CPP="<<std::locale().name()<<"\n";
    return Round222(std::string(argv[1])=="write",turkish,mode=="CPP-tr");
}
"""

with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    includes = "#define NOMINMAX\n#include <concepts>\n#include <ranges>\n#include <string_view>\n"
    (d / "probe.cpp").write_text(includes + src + library, encoding="utf-8")
    (d / "host.cpp").write_text(driver, encoding="utf-8")
    options = ["-DPASS_MEMORY"] if "EditPassStrength(" in src else []
    if os.name == "nt":
        cc = ["cl", "/nologo", "/std:c++latest", "/MD", "/EHsc", "/O2", "/fp:fast", "/utf-8"]
        paths = ["/I"+str(p) for p in (root / "external/simpleini", opti, backend)]
        subprocess.run([*cc, *options, *paths, "/LD", "probe.cpp", "/Fe:probe.dll",
                        "/link", "/IMPLIB:probe.lib"], cwd=d, check=True)
        subprocess.run([*cc, "host.cpp", "probe.lib", "/Fe:host.exe"], cwd=d, check=True)
        exe = d / "host.exe"
    else:
        cc = ["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O1"]
        subprocess.run([*cc, *options, "-isystem", root / "external/simpleini", "-I", opti, "-I", backend,
                        "-shared", "-fPIC", "probe.cpp", "-o", "libprobe.so"], cwd=d, check=True)
        subprocess.run([*cc, "host.cpp", "-L.", "-lprobe", "-Wl,-rpath,$ORIGIN", "-o", "host"], cwd=d, check=True)
        exe = d / "host"
    failures = 0
    for save, read in (("C","C"), ("C-en","C-en"), ("CPP-en","CPP-en"), ("C-tr","C-tr"),
                       ("CPP-tr","CPP-tr"), ("C","CPP-tr"), ("CPP-tr","C"), ("C","C-tr")):
        statuses = []
        for repeat in range(3):
            for op, language in (("write",save), ("read",read)):
                rc = subprocess.run([exe, op, language], cwd=d).returncode
                if rc not in (0,1) or (op == "write" and rc):
                    sys.exit("Host or library locale unavailable, or invalid fixture")
                if op == "read":
                    statuses.append(rc)
        print("RESULT", save, "->", read, statuses, flush=True)
        failures += sum(statuses)
    print("failed reopens", failures, "of 24")
    sys.exit(int(bool(failures)))
