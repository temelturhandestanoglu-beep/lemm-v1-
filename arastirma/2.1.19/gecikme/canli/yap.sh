# testin kendi modelini, icini gosterir halde kullanir
python3 - <<'P'
s=open('/home/claude/sade/kaynak/tests/latency219.cpp',encoding='utf-8').read()
s=s.replace('#include "../tools/dx9-x86/Latency219.h"','#include "/home/claude/sade/kaynak/tools/dx9-x86/Latency219.h"')
s=s.replace('int main(int argc, char** argv)','int test_main(int argc, char** argv)')
s=s.replace('    std::vector<double> gaps;                             // between','    struct Kare { double began, handed, waited, reading, behind, freed, generated; long long by, early; }; std::vector<Kare> kare;\n    std::vector<double> gaps;                             // between')
s=s.replace('int64_t by = -1; };','int64_t by = -1; int64_t early = 0; };')
s=s.replace('                seen[size_t(k)].began = t;\n','                seen[size_t(k)].began = t; seen[size_t(k)].early = mode == Beat ? start.Early() : 0;\n')
s=s.replace('    Result r;\n    const auto shown','    Result r;\n    for (int i = 0; i < frames; ++i) r.kare.push_back({ seen[i].began, seen[i].handed, seen[i].waited, seen[i].reading, seen[i].behind, seen[i].freed, seen[i].generated, (long long)seen[i].by, (long long)seen[i].early });\n    const auto shown')
open('ic.h','w',encoding='utf-8').write(s)
P
