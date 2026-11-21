"""Compile the actual Streamline frame selection and native evidence expression."""
from pathlib import Path
import subprocess,tempfile,re
root=Path(__file__).resolve().parents[1];s=(root/'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
a=s.index('    int frameIndex = -1;',s.index('bool Sl_Inputs::reportResource('));b=s.index('    if (type == FG_ResourceType::Velocity)',a);tracking=s[a:b]
expr=re.search(r'res.nativeGameHudless=([^;]+);',s)[1]
code=r'''
#include <cassert>
#include <optional>
#include <cstdint>
#define LOG_TRACE(...)
#define LOG_WARN(...)
namespace sl{enum Lifecycle{eOnlyValidNow,eValidUntilEvaluate,eValidUntilPresent};}
enum class FG_ResourceValidity{ValidNow,UntilPresent};enum class FG_ResourceType{HudlessColor};
struct FG{int GetIndex(){return 3;}int GetIndexWillBeDispatched(){return 3;}bool HasResource(FG_ResourceType,int){return false;}};
int mapped=-1,_currentIndex=3;int IndexForFrameId(uint64_t){return mapped;}
bool native(std::optional<uint32_t> frameId,sl::Lifecycle life){FG object;FG* fgOutput=&object;std::optional<FG_ResourceType> type=FG_ResourceType::HudlessColor;
 struct{sl::Lifecycle lifecycle;}tag{life};auto validity=FG_ResourceValidity::UntilPresent;
 TRACK
 return EXPR;}
int main(){mapped=-1;assert(!native(9,sl::eValidUntilPresent)&&"untracked frame cannot become current native evidence");mapped=3;assert(native(10,sl::eValidUntilPresent));assert(!native(10,sl::eOnlyValidNow));assert(!native(10,sl::eValidUntilEvaluate));assert(native(0,sl::eValidUntilPresent));assert(!native(std::nullopt,sl::eValidUntilPresent));mapped=2;assert(!native(9,sl::eValidUntilPresent));}
'''.replace('TRACK',tracking).replace('EXPR',expr)
with tempfile.TemporaryDirectory() as t:
 p=Path(t);(p/'test.cpp').write_text(code);subprocess.run(['g++','-std=c++20','-O2',str(p/'test.cpp'),'-o',str(p/'test')],check=True);subprocess.run([str(p/'test')],check=True)
print('PASS: actual Streamline evidence rejects unknown/stale frame and inferred lifetime')
