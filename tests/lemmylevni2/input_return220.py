from pathlib import Path
import subprocess
import tempfile
root=Path(__file__).resolve().parents[2]
menu=root / Path('OptiScaler/menu')
common=(menu/'menu_common.cpp').read_text(encoding="utf-8-sig")
inpt=(menu/'input/input_system.cpp').read_text(encoding="utf-8-sig")
base=(menu/'menu_overlay_base.cpp').read_text(encoding="utf-8-sig")
dx=(menu/'menu_overlay_dx.cpp').read_text(encoding="utf-8-sig")
def between(s,a,b):
 i=s.index(a);return s[i:s.index(b,i)]
def f(s,a):return between(s,a,'\n}')+'\n}\n'
assert 'OptiInput::EndFrame(_isVisible);' in f(common,'bool MenuCommon::RenderMenu()')
assert 'uint32_t state = MenuCommon::IsVisible() ? 1u : 0u;' in base
assert 'MenuChanged((ack.state & StateMenu) != 0);' in (root/'tools/dx9-x86/bridge.h').read_text()
assert 'if (!drawMenu)' in dx and 'MenuOverlayBase::HideMenu();' in dx
cpp=r'''
#include <cassert>
#include <cstdio>
#include <mutex>
#include <string>
#define LOG_INFO(...) ((void)0)
struct ImGuiIO {bool MouseDrawCursor,WantCaptureKeyboard,WantCaptureMouse;};
namespace ImGui {
 ImGuiIO i{};
 ImGuiIO& GetIO(){return i;}
 void* GetCurrentContext(){return &i;}
}
struct Current{
 bool MenuVisible=false,Focused=true,BlockMouse=false,BlockKeyboard=false,BlockCursor=false,
 ImGuiMouseDrawCursorForced=false, ExternalVirtualMouseInitialized=false,HasBlockedCursorScreenPos=false;
 int BlockedCursorScreenPos=0;std::mutex Mutex;
} _state;
int bypassHookDepth=0,gain=0,restore=0;
void UpdateImGuiMouseDrawCursorLocked(ImGuiIO&){} bool FollowsShownCursorLocked(){return true;}
void HandleBlockingFocusGainLocked(){gain++;}
void EndCursorClipBlockLocked(){restore++;}
void DrainDirectInputBufferedDataLocked(){}
void DrainXInputKeystrokesLocked(){}
void ResetButtonBlockedStateLocked(){}
void ResetRawInputBlockStateLocked(){}
void ResetRawInputSanitizeCacheLocked(){}
void LogInputHealthSnapshotLocked(const char*){}
void TrackNativeMouseSilenceLocked(){}
void ClearTransientState(){}
namespace OptiInput{
'''+between(inpt,'bool ShouldApplyBlockingPolicyLocked()','void HandleBlockingFocusGainLocked()')+f(inpt,'void ApplyMenuVisibilityChangeLocked(bool visible)')+f(inpt,'void EndFrame(bool menuVisible)')+f(inpt,'void SetMenuVisible(bool visible)')+r'''
}
namespace MenuCommon { bool _isVisible=false,_showMipmapCalcWindow=false,_showHudlessWindow=false;void HideMenu();bool IsVisible(){return _isVisible;} }
'''+f(common,'void MenuCommon::HideMenu()')+r'''
int blocked(){
  return (OptiInput::ShouldBlockKeyboardInputLocked()?1:0)+(OptiInput::ShouldBlockMouseInputLocked()?2:0)+(OptiInput::ShouldBlockCursorInputLocked()?4:0);
}
int main(){
  for(int mode=0;mode<4;mode++){
   int stranded=0,host=0;
   for(int n=0;n<1000;++n){
    MenuCommon::_isVisible=true;
    OptiInput::EndFrame(MenuCommon::_isVisible);
    assert(blocked()==7);
    // Mode 0: early return. Mode 1: HideMenu only. Mode 2: next successful EndFrame.
    // Mode 3: an explicit, synchronized input cancellation at terminal menu failure.
    if(mode)MenuCommon::HideMenu();
    if(mode==2)OptiInput::EndFrame(MenuCommon::_isVisible);
    if(mode==3)OptiInput::SetMenuVisible(false);
    if(blocked())++stranded;
    if(MenuCommon::IsVisible())++host;
    _state.Focused=false;assert(blocked()==0);_state.Focused=true;
    MenuCommon::HideMenu();OptiInput::EndFrame(false);assert(!blocked());
   }
   assert(stranded==(mode==0?1000:0)&&host==(mode==0?1000:0));
   std::printf("mode=%d blocked_native_while_focused=%d/1000 host_menu_bit=%d/1000\n",mode,stranded,host);
  }
  assert(gain==restore&&restore==4000);
}
'''
with tempfile.TemporaryDirectory() as tmp:
 p=Path(tmp)
 (p/'giris.cpp').write_text(cpp)
 subprocess.run(['g++','-Wall','-Werror','-Wextra','-std=c++20','-O1','-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie',str(p/'giris.cpp'),'-o',str(p/'giris')],check=True)
 subprocess.run([p/'giris'],check=True)
