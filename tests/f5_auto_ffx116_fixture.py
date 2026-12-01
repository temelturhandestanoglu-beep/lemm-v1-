"""A3 fixture renderer. Extract real production code; never compile from this module."""
from __future__ import annotations
import hashlib
from pathlib import Path
import re

from test_lmxxf_own_submit import idle_queue_tracking
from test_present_guide_safety import block, sections
from test_f5_preparation_hf6 import immediate_preparation

HERE = Path(__file__).resolve().parent
PRESENT = 'OptiScaler/dlssnr/amd/PresentExperimental.h'
HELPER = 'OptiScaler/dlssnr/amd/F5AutoFfx.h'


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Expected exactly one fixture anchor: {old!r}; got {text.count(old)}')
    return text.replace(old, new, 1)


def feature_defines(root):
    helper = (root / HELPER).read_text()
    signature = re.search(r'inline bool Observe\([^\n]+', helper).group()
    if 'bool rejectedNow)' in signature:
        argument = 1
    elif 'bool eligible)' in signature:
        argument = 0
    else:
        raise ValueError('Actual Observe argument semantics need explicit fixture review: ' + signature)
    reset = int(bool(re.search(r'inline void NoteReset\(State& s\)', helper)))
    return f'#define A3_REJECTED_ARGUMENT {argument}\n#define A3_HAS_RESET {reset}\n'


def policy_source(root):
    text = (root / PRESENT).read_text()
    fragments = {
        'F5_REQUESTED': block(text, '    bool F5Requested()'),
        'PROVIDER_REQUEST': re.search(r'const bool requestF5 = [^;]+;', text).group(),
        'CUT_DEADLINE': re.search(r'cutDeadline=orderedFg[^;]+;', text).group(),
        'CUT_PREFIX_CONDITION': re.search(r'if\((orderedFg && !usingNative && F5Requested\(\))\) \{', text).group(1),
    }
    source = (HERE / 'f5_auto_ffx116.cpp.in').read_text()
    for name, value in fragments.items():
        source = replace_once(source, '// @@' + name + '@@', value)
    return feature_defines(root) + source, fragments


def context_source(root, fixture_tests):
    """Use the unchanged legacy template with opt-in A3 boundary inputs.

    Observe116 records and forwards the *actual extracted call arguments*.
    It does not implement the counting predicate or reset policy. Existing 68
    cases keep fixtureDepth116=false and fixtureNrEdge116=false.
    """
    text = (root / PRESENT).read_text()
    body = sections(text)
    if 'MotionEvidence::FgConsumer' in text:
        body['fg_test_reader'] = ('const auto fgReader=MotionEvidence::FgConsumer::On<Fence>(reader);'
                                 'GuideReadLease scope;auto* fgLease=externalLease?externalLease:&scope;')
        body['cross_queue_reuse'] = block(text, '        if(crossQueueMotion) {')
        prefix = (root / 'OptiScaler/dlssnr/amd/F5CutPrefix.h').read_text()
        body['cut_methods'] = '\n'.join(block(prefix, marker) for marker in (
            '    HRESULT Submit(', '    template<class Remaining> LegacyGuideSafety::Completion Observe(',
            '    bool Count(', '    std::uint64_t ReadyCount()', '    std::uint64_t LateCount()'))
    flow = (root / 'OptiScaler/dlssnr/amd/F5LegacyFlow.cpp').read_text()
    body['f5_safety'] = block(flow, 'LegacyGuideSafety::Decision F5LegacyFlow::Safety(').replace(
        'F5LegacyFlow::Safety(', 'Safety(', 1)
    for name in ('remaining_budget', 'snapshot_wait'):
        body[name] = body[name].replace('Lemmylevni::NrContinuity::CpuNowNs()', 'NC::CpuNowNs()')
    backend = (root / 'OptiScaler/dlssnr/backend/LmxxfBackend.cpp').read_text()
    header = (root / 'OptiScaler/dlssnr/backend/LmxxfBackend.h').read_text()
    body['backend'] = block(backend, 'bool LmxxfBackend::SubmitOwnLists(').replace(
        'LmxxfBackend::SubmitOwnLists(', 'Backend::SubmitOwnLists(', 1)
    body['idle_tracking'] = idle_queue_tracking(backend, header)
    body['backend_types'] = '\n'.join(re.search(pattern, header).group() for pattern in (
        r'using BeforeOwnConsumer = [^;]+;', r'struct OwnSubmission \{[^}]+\};', r'using FinishOwnConsumer = [^;]+;'))
    body['backend_decl'] = re.search(r'bool SubmitOwnLists\([^;]+;', header).group()
    # The entire original branch, including the new hook when implemented.
    body['nr_edge116'] = block(text, '        if ((mochizuki || daniel) && neural && !lastNeural)')
    reset_enum = block((root / 'OptiScaler/telemetry/NrContinuity.h').read_text(), 'enum Reset : unsigned') + ';'
    # Optional context-owned synchronization helper: it is extracted if the
    # implementation chooses this spelling. Its absence in 1.1.5 is expected.
    sync = block(text, '    void NoteF5AutoReset()') if '    void NoteF5AutoReset()' in text else ''
    body['auto_ffx_members'] += '\n' + sync
    original_update = body['update']
    body['update'] = replace_once(original_update, 'Lemmylevni::F5Auto::Observe(', 'Observe116(')
    trace = r'''
    bool fixtureDepth116=false,fixtureNrEdge116=false,lastNeural=false;
    unsigned fixtureNrFlags116=0;
    struct AutoObservation116 {
        bool counted=false,rejected=false,switched=false,latchedBefore=false;
        unsigned settleBefore=0;
        LegacyGuideSafety::Reason reason=LegacyGuideSafety::Reason::Unknown;
    } autoObservation116;
    bool Observe116(Lemmylevni::F5Auto::State& state,std::uint32_t percent,
                    std::uint32_t engine,bool counted,bool lastArgument) {
        autoObservation116={};autoObservation116.counted=counted;
        autoObservation116.reason=lastGuideSafety.reason;
        autoObservation116.latchedBefore=state.ffx;
#if A3_HAS_RESET
        autoObservation116.settleBefore=state.settle;
#endif
        autoObservation116.rejected=A3_REJECTED_ARGUMENT?lastArgument:!lastArgument;
        const bool changed=Lemmylevni::F5Auto::Observe(state,percent,engine,counted,lastArgument);
        autoObservation116.switched=changed;return changed;
    }
    void NrEdge116(bool neural) {
        struct {unsigned resetFlags=0;} observation;
// @@NR_EDGE116@@
        lastNeural = neural;
        fixtureNrFlags116=observation.resetFlags;
    }
'''.replace('// @@NR_EDGE116@@', body['nr_edge116'])
    fixture = (fixture_tests / 'present_guide_safety_fixture.cpp.in').read_text()
    fixture = replace_once(fixture, '// @@PRODUCTION_AUTO_FFX_MEMBERS@@',
                           '// @@PRODUCTION_AUTO_FFX_MEMBERS@@\n' + trace)
    fixture = replace_once(fixture, 'const auto prepared=PrepareCore(nullptr,source);',
                           'const auto prepared=PrepareCore(fixtureDepth116?&resourceStorage:nullptr,source);')
    fixture = replace_once(fixture, 'lastFlowValid=prepared.valid;lastReset=lastBridgeReset=prepared.reset;',
                           'lastFlowValid=prepared.valid;lastReset=lastBridgeReset=prepared.reset;\n'
                           '        if(fixtureNrEdge116)NrEdge116(true);')
    fixture = replace_once(fixture, 'namespace NC {', 'namespace NC {\n' + reset_enum)
    addon = (fixture_tests / 'f5_auto_ffx115_present.cpp.in').read_text()
    addon += '\n' + (HERE / 'f5_auto_ffx116_present.cpp.in').read_text()
    fixture = replace_once(fixture, '// @@E2_ADDITIVE_CASES@@', addon)
    fixture = replace_once(fixture, 'if(test.starts_with("e2-"))',
                           'if(test.starts_with("a3-")){F5AutoFfx116Case(c,test);}\n        else if(test.starts_with("e2-"))')
    fixture = replace_once(fixture, '// @IMMEDIATE_PREPARATION@', immediate_preparation(root, 'Device'))
    for name, value in body.items():
        fixture = fixture.replace('// @@PRODUCTION_' + name.upper() + '@@', value)
    defines = feature_defines(root) + '#define FIXTURE_DETERMINISTIC_HOST_TIMING\n'
    if 'fg_test_reader' in body:
        defines += '#define B1_ADMISSION_COUNTERS\n'
    if 'guideSubmitted' in body['history_guard']:
        defines += '#define HAS_GUIDE_SUBMISSION_FLAG\n'
    if 'observedTick' in body['snapshot'] or 'LegacyGuideSafety::Snapshot' in body['snapshot']:
        defines += '#define HAS_GUIDE_OBSERVED_TICK\n'
    missing = re.findall(r'//\s*@@?[A-Z_0-9]+@@?', fixture)
    if missing:
        raise ValueError('Unfilled fixture production anchors: ' + ', '.join(missing))
    body['update_uninstrumented116'] = original_update
    body['nr_reset_enum116'] = reset_enum
    return defines + fixture, body


def write_unit(out, name, source, fragments):
    destination = out / name
    destination.mkdir(parents=True, exist_ok=False)
    unit = destination / (name + '.cpp')
    unit.write_text(source)
    for key, value in fragments.items():
        (destination / (key + '.cpp.txt')).write_text(value + '\n')
    return {'source': str(unit), 'sha256': hashlib.sha256(source.encode()).hexdigest(),
            'section_sha256': {key: hashlib.sha256(value.encode()).hexdigest() for key, value in fragments.items()}}
