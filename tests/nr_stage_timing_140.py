#!/usr/bin/env python3
"""Production placement contract: helper tests exercise the state, this checks its real callers."""
from pathlib import Path
s=Path('OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text()
assert 'runtime->last_gpu_ms(); ms > 0' not in s, 'old retained callback duration is sampled again on every record'
assert s.index('#define VK_USE_PLATFORM_WIN32_KHR') < s.index('#include "MochizukiStageQueries.h"')
assert 'ConsumeTiming(slot)' in s
assert s.index('ConsumeTiming(slot)') < s.index('vkResetFences(vk.device, 1, &done[slot])')
run=s[s.index('void RunNetwork('):s.index('// The game\'s device, queue and producer queues given back.')]
assert run.count('vkWaitForFences(')==1, 'timing must not add waits'
assert run.index('VkCheck(waited') < run.index('ConsumeTiming(slot)') < run.index('vkResetFences(vk.device, 1, &done[slot])')
assert run.index('Submit(c, sub.produced') < run.index('timingPending[slot].Submitted(') < run.index('producer->Wait(')
assert run.index('hooks.dropSubmitAt') < run.index('Submit(c, sub.produced')
assert run.index('WriteTiming(c, slot, 2') < run.index('RecordReno(c, frame') < run.index('WriteTiming(c, slot, 3')
assert run.index('WriteTiming(c, slot, 0') < run.index('auto upload')
assert run.index('firstOutput.buffer') < run.index('WriteTiming(c, slot, 1') < run.index('vkEndCommandBuffer')
assert 'VK_QUERY_RESULT_WAIT_BIT' not in s
assert 'MOCHIZUKI_NR_FEATURE_STAGE_TIMING' in s
ui=Path('OptiScaler/dlssnr/DlssNr_Menu.cpp').read_text()
assert 'Tamamlanan Stage GPU' in ui and 'Ağ geri çağrısı GPU' in ui and 'Köprü GPU' in ui
capture=Path('OptiScaler/dlssnr/capture/NrCaptureDx12.h').read_text()
assert 'info.struct_size!=sizeof(info)' not in capture, 'new host must preserve capture support for older complete runtime Info'
assert 'frame.header.infoBytes' in capture and 'CaptureInfo(v.header,v.info,info)' in capture

print('stage timing production placement/UI/capture: passed')
