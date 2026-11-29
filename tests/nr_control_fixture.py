"""Production compatibility controls and native stack selection for the CPU ABI fixture."""
from pathlib import Path
import re
from test_mochizuki_model_alias20 import function

def controls(repo, unit, *, config_has_reno=False):
    backend=repo/'OptiScaler/dlssnr/backend'
    host=(backend/'LmxxfBackend.cpp').read_text()
    native=(backend/'mochizuki_runtime/MochizukiNrRuntime.cpp').read_text()
    reno=(repo/'third_party/mochizuki/windows/src/core/nr_renodx.hpp').read_text()
    config=(repo/'OptiScaler/Config.h').read_text()
    overrides=(backend/'MochizukiControlOverrides.inc').read_text()
    names=sorted(set(re.findall(r'cfg\.(Mochizuki\w+)',overrides)))
    fields=[next(line for line in config.splitlines() if re.match(r'\s*CustomOptional<.*> '+name+r'\s*\{',line)) for name in names]
    if not config_has_reno:
        fields.append(config[config.index('#define MZR_F'):config.index('#undef MZR_B')+len('#undef MZR_B')])
    macros='inline unsigned controlErrorLogs{};\n#define LOG_INFO(...) ((void)0)\n#define LOG_ERROR(...) ((void)++controlErrorLogs)\n'
    prefix='#include <cmath>\n#include <cstring>\n#include "'+str(repo/'third_party/mochizuki/windows/src/core/nr_fast_passes.hpp')+'"\n'+macros
    runtime_settings = reno[reno.index('inline constexpr uint32_t kMaxUnlockedPasses'):reno.index('// RenoDX\'s ComputeNrWorkingResolution')]
    san = native[native.index('    out.renodx = c.renodx'):native.index('#undef RDX_B', native.index('    out.renodx = c.renodx'))+12]
    choice = next(s.strip() for s in native.splitlines() if 'const uint32_t passes = renodx ? nr::renodx::stack_passes' in s)
    # Record the CPU ABI call. Use the runtime's actual RenoDX Sanitise expansion,
    # settings type, stack helper and stack-selection expression. No DLL or GPU runs.
    adapter = ('namespace nr::renodx {\n'+runtime_settings+'\n}\n'
        'struct RuntimeSubset { bool renodx{},styleGrade{}; uint32_t drsMode{}; nr::renodx::Settings reno{}; };\n'
        'RuntimeSubset submitted; unsigned attempts{}, lastSent{}, effective{}, controlRc{}; bool throwControls{}; void* controlSession{}; unsigned errorReads{};\n'
        'float San(float v,float lo,float hi,float def){return std::isfinite(v)?std::clamp(v,lo,hi):def;}\n'
        'RuntimeSubset Sanitized(const MochizukiNrControls& c){RuntimeSubset out{};\n'
        +next(line for line in native.splitlines() if 'out.drsMode = c.drs_mode' in line)+'\n'
        +san+'\nreturn out; }\n'
        'int32_t CaptureControls(void* session,const MochizukiNrControls* supplied){\n'
        '++attempts; controlSession=session; lastSent=supplied->reno_passes; if(throwControls)throw std::runtime_error("control unwind"); if(controlRc)return -831;\n'
        'submitted=Sanitized(*supplied);return LMXXF_NR_OK; }\n'
        'unsigned Effective(unsigned framePasses){const auto renodx=submitted.renodx;\n'
        'const auto& reno=submitted.reno; '+choice+' return passes; }\n')
    methods=[next(x for x in host.splitlines() if x.startswith('float MzSetting('))]
    methods.extend(function(host, marker) for marker in ('bool MochizukiTemporalEnabled(', 'uint32_t MochizukiDrs(', 'void FillMochizukiControls(', 'void ApplyMochizukiControls(', 'bool LmxxfBackend::SendControls('))
    return prefix+unit.replace('// @CONTROL_CONFIG@','\n'.join(fields)).replace('// @CONTROL_CONSUMER@',adapter).replace('// @CONTROL_HOST@','\n'.join(methods))
