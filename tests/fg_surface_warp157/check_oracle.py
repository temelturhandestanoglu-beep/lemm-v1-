#!/usr/bin/env python3
"""Portable check of the actual harness fixture/oracle helpers, not a WARP test."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent
source = (root / "warp.cpp").read_text()
helpers = source[source.index("static uint16_t Half("):source.index("struct Warp {")]
oracle = source[source.index("static void Inputs("):source.index("int main(")]
main = r'''
int main() {
    Case c{"known-2-to-4",2,2,4,4,true,true,true,false,false};
    std::vector<std::array<uint16_t,2>> m; std::vector<float> d; Inputs(c,m,d);
    Output out; out.motion.resize(16); out.depth.resize(16);
    const float v[4]={16,8,-8,-16};
    for(unsigned y=0;y<4;++y) for(unsigned x=0;x<4;++x) {
        out.motion[y*4+x]={v[x],-v[x]}; out.depth[y*4+x]=x<2?.8f:.2f;
    }
    auto baseline=Verify(c,out,m,d);
    if(!baseline.pass || baseline.checked!=48) return 1;
    out.motion[1]={16,-16};
    if(Verify(c,out,m,d).pass) return 2;
    c.pattern=1; Inputs(c,m,d);
    const float a[4]={160,157.5f,152.5f,150};
    for(unsigned y=0;y<4;++y) for(unsigned x=0;x<4;++x)
        out.motion[y*4+x]={a[x],-a[x]};
    for(unsigned y=0;y<4;++y) for(unsigned x=0;x<4;++x)
        out.depth[y*4+x]=d[x<2?0:1];
    if(!Verify(c,out,m,d).pass) return 3;
    out.motion[1]={158.25f,-158.25f};
    if(Verify(c,out,m,d).pass) return 4;
    std::cout<<"PASS portable fixture/oracle helpers; no D3D12 execution\n";
}
'''
unit = """#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <limits>
#include <sstream>
#include <string>
#include <vector>
using UINT=unsigned;
""" + helpers + oracle + main
out = root / "local-checks"
out.mkdir(exist_ok=True)
cpp = out / "oracle.cpp"
cpp.write_text(unit)
exe = out / "oracle"
subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", str(cpp), "-o", str(exe)], check=True)
sys.exit(subprocess.run([str(exe)]).returncode)
