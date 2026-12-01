#!/usr/bin/env python3
"""1.1.6 G3: final-image XeFG is retired for the swapchain after persistent guide rejection.

(1) The production call sites (D3D11 bridge, D3D12 overlay path) gate StartNewFrame, tagging and EvaluateState
behind FinalImageRetire::Skip and drop their own Deactivate on the retirement frame; the menu shows one
notification and the status suffix. (2) The production header OptiScaler/framegen/xefg/XeFGFinalImageRetire.h is
run on the CPU through a present loop in production order (Skip -> StartNewFrame -> EvaluateState/Activate ->
tags -> Offer -> own Deactivate)."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DX11 = 'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp'
DX12 = 'OptiScaler/menu/menu_overlay_dx.cpp'
MENU = 'OptiScaler/menu/menu_common.cpp'


def source_test():
    dx11 = (ROOT / DX11).read_text()
    skip = dx11.index('Lemmylevni::FinalImageRetire::Skip(Lemmylevni::FinalImageRetire::Route::Dx11, _fgSwapChain,')
    gate = dx11.index('if (_fg && State::Instance().activeFgInput == FGInput::Upscaler && !finalImageRetired)')
    assert skip < gate < dx11.index('deliveryId=_fg->StartNewFrame();', gate)
    assert gate < dx11.index('[&] { _fg->EvaluateState(_dx12Device, constants); });', gate)
    offer = dx11.index('Lemmylevni::FinalImageRetire::Offer(\n                    Lemmylevni::FinalImageRetire::Route::Dx11')
    assert dx11.index('const bool depthTagged', gate) < offer
    assert 'if (!retiredLine && (!xefgProvider || !xefgProvider->RecoverableAdmission()))' in dx11

    dx12 = (ROOT / DX12).read_text()
    body = dx12[dx12.index('void MenuOverlayDx::FinalImageFrameGen('):]
    skip = body.index('Lemmylevni::FinalImageRetire::Skip(Lemmylevni::FinalImageRetire::Route::Dx12, state.currentFGSwapchain,')
    assert body.index('if(cutOwner && sourceLease!=fg)return;') < skip < body.index('fg->StartNewFrame();')
    assert skip < body.index('fg->EvaluateState(device.Get(), constants);')
    assert body.index('const bool depthTagged') < body.index('Lemmylevni::FinalImageRetire::Offer(Lemmylevni::FinalImageRetire::Route::Dx12, fg,')
    assert 'if (!retiredLine && (!xefgProvider || !xefgProvider->RecoverableAdmission()))' in body

    menu = (ROOT / MENU).read_text()
    assert 'if (Lemmylevni::FinalImageRetire::TakeNotification())' in menu
    assert 'ImGuiToastType::Warning, 20000,\n            Lemmylevni::FinalImageRetire::NotificationText });' in menu
    assert 'if (Lemmylevni::FinalImageRetire::Active()) statusLine.append(" | FG: çalışmıyor");' in menu
    print('PASS call sites', flush=True)


PROGRAM = r'''#include "OptiScaler/framegen/xefg/XeFGFinalImageRetire.h"
#include <cassert>
#include <cstdio>
#include <string>
#include <vector>
using namespace Lemmylevni::FinalImageRetire;
struct XeFG {
    bool active=false; unsigned activations=0, deactivations=0, starts=0, tags=0;
    std::uint64_t presented=0; xefg::TagReject last=xefg::TagReject::None; std::uint64_t slotClosed=0;
    void Activate(){ active=true; ++activations; }
    void Deactivate(){ active=false; ++deactivations; }
    std::uint64_t SuccessfulPresents() const { return presented; }
    xefg::TagReject LastTagReject() const { return last; }
    std::uint64_t TagRejectCount(xefg::TagReject r) const { return r==xefg::TagReject::SlotClosed ? slotClosed : 0; }
};
struct Bare { bool active=false; unsigned activations=0, deactivations=0, starts=0, tags=0;
              void Activate(){ active=true; ++activations; } void Deactivate(){ active=false; ++deactivations; } };
struct Chain { int sc; int output=1; bool enabled=true, shutdown=false; std::vector<std::string> lines{}; unsigned presents=0;
               explicit Chain(int s) : sc(s) {} };

const void* Swapchain(const Chain& r){ return reinterpret_cast<const void*>(static_cast<std::uintptr_t>(0x1000+r.sc)); }
// One present in production order. accept(): whether this frame's motion and depth pair is accepted.
template<class P, class Accept>
void Present(Chain& r, P& fg, bool usable, Accept accept, bool recoverable=false){
    ++r.presents;                                   // the game's present always happens
    if (Skip(Lemmylevni::FinalImageRetire::Route::Dx11, Swapchain(r), &fg, r.output, r.enabled, r.shutdown)) return;
    if (r.enabled) ++fg.starts;                     // StartNewFrame
    if (usable && r.enabled && !fg.active) fg.Activate();  // EvaluateState
    if (!r.enabled && fg.active) fg.Deactivate();
    if (!usable || !fg.active) return;              // tags only on usable frames of an active provider
    ++fg.tags;
    const bool accepted = accept();
    if constexpr (requires { fg.slotClosed; }) if (!accepted) { ++fg.slotClosed; fg.last=xefg::TagReject::SlotClosed; }
    const auto line = Offer(Lemmylevni::FinalImageRetire::Route::Dx11, &fg, &fg, accepted);
    if (line) r.lines.push_back(*line);
    if (!accepted && !line && !recoverable) fg.Deactivate();
}
int main(){
    auto never=[]{ return false; };
    // 1. DoW4: every offer rejected, Deactivate after each, Activate on the next frame.
    { Chain r{1}; XeFG x; unsigned retiredAt=0, deactAtRetire=0, offered=0;
      for (int i=1;i<=2000;++i){
          const unsigned tags=x.tags, deact=x.deactivations;
          Present(r,x,true,never);
          if (x.tags!=tags) ++offered;
          if (!retiredAt && !r.lines.empty()){ retiredAt=i; deactAtRetire=x.deactivations-deact; }
      }
      assert(r.lines.size()==1 && deactAtRetire==1 && offered==RejectLimit);
      const unsigned activationsAfter=x.activations, deactivationsAfter=x.deactivations, startsAfter=x.starts;
      for (int i=0;i<1000;++i) Present(r,x,true,never);
      assert(x.activations==activationsAfter && x.deactivations==deactivationsAfter && x.starts==startsAfter);
      assert(r.presents==3000 && r.lines.size()==1 && !x.active);
      assert(r.lines[0].starts_with("FG-FINAL-IMAGE-RETIRED route=dx11 reason=SlotClosed presents="));
      assert(r.lines[0].ends_with(" counts=SlotClosed:600"));
      assert(TakeNotification() && !TakeNotification() && Active());
      std::printf("PASS persistent-reject retiredAt=%u %s\n", retiredAt, r.lines[0].c_str()); }
    // 2. Unusable frames neither count nor reset; recoverable admission (no own Deactivate) retires the same way.
    { Chain r{2}; XeFG x; unsigned offered=0;
      for (int i=0; r.lines.empty() && i<5000; ++i){ const unsigned t=x.tags; Present(r,x,i%3!=0,never,true); if(x.tags!=t)++offered; }
      assert(r.lines.size()==1 && offered==RejectLimit && x.deactivations==1);
      TakeNotification(); std::puts("PASS unusable-frames-ignored"); }
    // 3. An accepted pair now and then resets the count: no retirement.
    { Chain r{3}; XeFG x; int n=0;
      for (int i=0;i<5000;++i) Present(r,x,true,[&]{ return ++n%500==0; });
      assert(r.lines.empty() && !TakeNotification() && !Active()); std::puts("PASS intermittent-accept"); }
    // 4. A provider that dispatched once (a matched present) never retires on this tracker.
    { Chain r{4}; XeFG x; int i=0;
      for (;i<5000;++i){ if(i==10) x.presented=1; if(i==20) x.presented=0; Present(r,x,true,never); }
      assert(r.lines.empty() && !TakeNotification()); std::puts("PASS dispatched-once"); }
    // 5. A provider that cannot report dispatches never retires.
    { Chain r{5}; Bare b; for (int i=0;i<5000;++i) Present(r,b,true,never);
      assert(r.lines.empty() && !TakeNotification()); std::puts("PASS unknown-provider"); }
    // 6. Resets: swapchain recreated, FGEnabled false->true, FG output changed; shutdown never skips.
    auto retire=[&](Chain& r, XeFG& x){ for (int i=0; r.lines.empty() && i<5000; ++i) Present(r,x,true,never);
                                          assert(r.lines.size()==1); TakeNotification(); r.lines.clear(); };
    { Chain r{6}; XeFG x; retire(r,x); const unsigned a=x.activations;
      r.sc=7; Present(r,x,true,never); assert(x.activations==a+1 && !Active());
      retire(r,x); std::puts("PASS reset-swapchain"); }
    { Chain r{8}; XeFG x; retire(r,x); const unsigned a=x.activations;
      r.enabled=false; Present(r,x,true,never); assert(x.activations==a && !Active());
      r.enabled=true; Present(r,x,true,never); assert(x.activations==a+1);
      retire(r,x); std::puts("PASS reset-fg-toggle"); }
    { Chain r{9}; XeFG x; retire(r,x); const unsigned a=x.activations;
      r.output=2; Present(r,x,true,never); assert(x.activations==a+1);
      std::puts("PASS reset-output"); }
    { Chain r{10}; XeFG x; retire(r,x);
      r.shutdown=true; assert(!Skip(Lemmylevni::FinalImageRetire::Route::Dx11,Swapchain(r),&x,r.output,true,true));
      std::puts("PASS shutdown-not-skipped"); }
    // Routes are independent.
    { XeFG x; int sc=11; assert(!Skip(Lemmylevni::FinalImageRetire::Route::Dx12,&sc,&x,1,true,false)); }
    assert(std::string(NotificationText)=="Ara kare bu oyunda hazırlanamadı (hareket/derinlik kabul edilmedi).\nOyun ara karesiz sürüyor. Ayrıntı: OptiScaler.log");
    assert(std::string(NotificationText).find('%')==std::string::npos);
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()
    source_test()
    with tempfile.TemporaryDirectory() as temp:
        out = (args.out or Path(temp)).resolve()
        out.mkdir(parents=True, exist_ok=True)
        (out / 'retire.cpp').write_text(PROGRAM)
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all', '-I', str(ROOT), str(out / 'retire.cpp'), '-o',
                        str(out / 'retire')], check=True)
        subprocess.run([str(out / 'retire')], check=True, timeout=60)
    print('PASS test_final_image_retire116')


if __name__ == '__main__':
    sys.exit(main())
