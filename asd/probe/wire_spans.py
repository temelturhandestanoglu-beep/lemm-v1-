"""Extend only the disposable diagnostic build after runtime.diff and tests.diff."""
from pathlib import Path
import shutil
import sys

HERE=Path(__file__).resolve().parent
APP=Path('OptiScaler')


def swap(text,old,new,n=1):
    if text.count(old)!=n:
        raise ValueError('unexpected source anchor '+old[:52])
    return text.replace(old,new)


def wire():
    trace=APP/'misc/HitchTrace.h'
    hooks=APP/'hooks/D3D12_Hooks.cpp'
    s=trace.read_text(encoding='utf8')
    h=hooks.read_text(encoding='utf8')
    s=swap(s,'#include "HitchMeter.h"', '#include "HitchMeter.h"\n#include "spans.h"')
    s=swap(s,'    if (!clock.Tick(chain, Now(), LEMMY_HITCH_BASE_FPS))','''    const auto now = Now();
    if (!output)
    {
        static thread_local unsigned last = 0;
        const auto id = Spans::generation.load();
        if (id != last)
        {
            Spans::base = {};
            last = id;
        }
        if ((id & 1u) && Spans::base.advance(Spans::events, chain, now, GetCurrentThreadId(), LEMMY_HITCH_BASE_FPS))
        {
            try
            {
                Spans::report(Spans::base.done, GetCurrentThreadId(), LEMMY_HITCH_BASE_FPS,
                              [](const char* line) { LOG_INFO("{}", line); });
            }
            catch (...) {}
        }
    }
    if (!clock.Tick(chain, now, LEMMY_HITCH_BASE_FPS))''')
    h=swap(h,'#include <misc/HitchTrace.h>','#include <misc/HitchTrace.h>\n#include <misc/span_device.h>')
    h=swap(h,'    LemmyHitch::Base().Spend(LemmyHitch::Kind::Allocation, LemmyHitch::Now() - allocStart);',
           '''    const auto allocEnd = LemmyHitch::Now();
    LemmyHitch::Base().Spend(LemmyHitch::Kind::Allocation, allocEnd - allocStart);
    LemmyHitch::Spans::finish(LemmyHitch::Spans::Api::Alloc, allocStart, allocEnd, created, ppvResource);''',2)
    h=swap(h,'    HookToCommandList(InDevice);','''#ifdef LEMMY_HITCH_BASE_FPS
    // Emit paired data only when both resource paths are already requested.
    if (o_CreateSampler && o_CreateCommittedResource && o_CreatePlacedResource &&
        (Config::Instance()->UESpoofIntelAtomics64.value_or_default() ||
         Config::Instance()->DlssNrEnabled.value_or_default()))
    {
        if (!LemmyHitch::Spans::connect(realDevice ? realDevice : InDevice))
            LOG_WARN("DX12 timing unavailable");
    }
#endif
    HookToCommandList(InDevice);''')
    start='static void UnhookDevice()\n{\n    LOG_FUNC();'
    h=swap(h,start,start+'''
#ifdef LEMMY_HITCH_BASE_FPS
    if (!LemmyHitch::Spans::connect(nullptr))
        LOG_ERROR("DX12 timing disconnect failed");
#endif''')
    for name in ('spans.h','span_device.h'):
        dst=APP/'misc'/name
        if dst.exists():
            raise ValueError('already installed')
        shutil.copyfile(HERE/name,dst)
    trace.write_text(s,encoding='utf8',newline='\n')
    hooks.write_text(h,encoding='utf8',newline='\n')
    print('SPAN_WIRE diagnostic only, output schedule preserved')


if __name__=='__main__':
    if len(sys.argv)!=2 or sys.argv[1]!='--scratch':
        raise SystemExit('Use after the pinned patches in a disposable candidate')
    wire()
