#include <dlssnr/amd/DepthProvenance.h>
#include <cassert>
#include <cstdio>
using namespace Dx12SceneDepth;
int main() {
    RecordingStamp a, b;
    assert(!a.Eligible());
    a.Reset(); assert(a.Eligible());
    a.Predication(true); assert(!a.Eligible());
    a.Predication(false); a.BeginPass(true); assert(!a.Eligible());
    a.EndPass(); assert(!a.Eligible());
    a.BeginPass(false); a.EndPass(); assert(a.Eligible());
    a.Write(0,11,8); b.Reset(); b.Write(0,11,7); b.Write(1,23,8);
    assert(b.Last(0,11)==7 && b.Last(1,23)==8 && !b.Last(0,24));
    Freshness f; auto one=f.Begin(); assert(!f.Take());
    f.End(one,true); assert(f.Take()==one && !f.Take());
    one=f.Begin(); f.End(one,true); auto newer=f.Begin();
    assert(!f.Take()); f.End(newer,false); assert(!f.Take());
    one=f.Begin(); newer=f.Begin(); f.End(newer,true); f.End(one,true); assert(!f.Take());
    one=f.Begin(); f.Reset(); f.End(one,true); assert(!f.Take());
    one=f.Begin(); f.End(one,true); newer=f.Begin(); f.End(newer,true);
    assert(f.Take()==newer);
    std::puts("unknown/active/suspended veto; hidden writer; pending/miss/overlap/reset veto; newest consumed once");
}
