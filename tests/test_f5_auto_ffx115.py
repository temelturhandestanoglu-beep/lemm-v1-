#!/usr/bin/env python3
"""E2 policy, actual Context transition, and cb755cac disabled-output comparison.

Every legacy guide fixture case stays enabled. Only the modeled Queue's elapsed
diagnostic clock is fixed for byte comparison; production timing is untouched.
An absent E2 header is reported as a missing feature, not a compiler RED. The
old production Context is also executed and exposes its unchanged F5 provider.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

BASE = 'cb755caca94290c42fbb71cdf4caa08331b8bd82'
PRESENT = 'OptiScaler/dlssnr/amd/PresentExperimental.h'
HELPER = 'OptiScaler/dlssnr/amd/F5AutoFfx.h'
PRODUCTION = (PRESENT, HELPER, 'OptiScaler/Config.h', 'OptiScaler/Config.cpp',
              'OptiScaler/dlssnr/DlssNr_Menu.cpp', 'OptiScaler/menu/menu_common.cpp',
              'OptiScaler/telemetry/LemmylevniMeasure.h', 'OptiScaler/OptiScaler.vcxproj',
              'OptiScaler/OptiScaler.vcxproj.filters')
SHARED = ('OptiScaler/dlssnr/amd/F5LegacyFlow.cpp', 'OptiScaler/dlssnr/amd/F5LegacyFlow.h',
          'OptiScaler/dlssnr/amd/LegacyGuideSafety.h', 'OptiScaler/dlssnr/amd/MotionEvidence.h',
          'OptiScaler/dlssnr/amd/F5CutPrefix.h', 'OptiScaler/dlssnr/amd/FlowContinuity.h',
          'OptiScaler/dlssnr/amd/GuideReadLease.h', 'OptiScaler/dlssnr/backend/LmxxfBackend.cpp',
          'OptiScaler/dlssnr/backend/LmxxfBackend.h', 'OptiScaler/menu/LemmylevniStatusLine.h')
UNIT_CASES = ('disabled_10000', 'below_threshold_71', 'threshold_72_and_latch',
              'ignored_decisions', 'percent_change_clears', 'engine_change_clears', 'closed_predicates')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def block(text, marker):
    begin = text.index(marker)
    opening = text.index('{', begin)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[begin:end]


def constant_cases(path):
    values = {}
    for node in ast.parse(path.read_text()).body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1 and
                isinstance(node.targets[0], ast.Name) and node.targets[0].id in ('HF4_CASES', 'CASES')):
            values[node.targets[0].id] = eval(compile(ast.Expression(node.value), str(path), 'eval'),
                                             {'__builtins__': {}}, values)
    return tuple(values['CASES'])


def contracts(repo):
    text = {p: (repo / p).read_text() if (repo / p).exists() else '' for p in PRODUCTION}
    records = []

    def check(name, fn):
        try:
            details = fn()
            records.append({'case': name, 'passed': True, 'details': details})
        except (AssertionError, ValueError, AttributeError) as error:
            records.append({'case': name, 'passed': False, 'error': str(error)})

    def helper():
        assert text[HELPER], 'Missing E2 feature: F5AutoFfx.h is absent'
        assert 'constexpr std::uint32_t Window = 240;' in text[HELPER], 'E2 decision window differs'
        for path in ('OptiScaler/OptiScaler.vcxproj', 'OptiScaler/OptiScaler.vcxproj.filters'):
            assert text[path].count('ClInclude Include="dlssnr\\amd\\F5AutoFfx.h"') == 1, path + ': helper not registered exactly once'
        return {'window': 240, 'project_registrations': 2}

    def config():
        header, source = text['OptiScaler/Config.h'], text['OptiScaler/Config.cpp']
        assert re.search(r'CustomOptional<int> F5AutoFfxPercent\s*\{\s*0\s*\};', header), 'Actual Config default is not 0'
        expected = 'if(auto value=readInt("DlssNr","F5AutoFfxPercent");value.has_value())\n                F5AutoFfxPercent.set_from_config(*value<=0?0:std::clamp(*value,10,90));'
        assert expected in source, 'Actual Config read/clamp statement differs'
        assert source.index(expected) > source.index('NrPresentWaitCapMs.set_from_config'), 'E2 read location differs'
        save = 'ini.SetValue("DlssNr", "F5AutoFfxPercent", GetIntValue(Instance()->F5AutoFfxPercent.value_for_config()).c_str());'
        assert source.count(save) == 1, 'Actual Config save is missing or duplicated'
        assert 'CustomOptional<int> NrPresentWaitCapMs { 100 };' in header, 'C1 default changed'
        return {'default': 0, 'positive_clamp': [10, 90], 'nonpositive': 0, 'nr_cap_default': 100}

    def context():
        present = text[PRESENT]
        assert '#include "F5CutPrefix.h"\n#include "F5AutoFfx.h"' in present, 'Required include location differs'
        assert 'Lemmylevni::F5Auto::State f5Auto{};' in present, 'Actual Context auto state missing'
        requested = block(present, '    bool F5Requested()')
        assert 'return engine==1 && !Lemmylevni::F5Auto::UseFfx(f5Auto,' in requested, 'All-engine guard differs'
        assert present.count('F5Requested()') == 4, 'Expected one helper and exactly three call sites'
        assert 'const bool requestF5 = !usingNative && F5Requested();' in present
        assert 'cutDeadline=orderedFg && F5Requested();' in present
        assert 'if(orderedFg && !usingNative && F5Requested()) {' in present
        update = block(present, '    void UpdateGuideSafety(')
        observe = update.index('if(Lemmylevni::F5Auto::Observe(')
        assert update.index('if(sceneCut)') < observe < update.index('using R=FrameLifecycle::ResetReason;')
        if 'inline void NoteReset(State& s)' in text[HELPER]:
            assert re.search(r'useF5 && submissionProven && !stopped && lastFlowValid && !sceneCut && lastDepthReal &&\s+'
                             r'lastGuideFrame\.boundaryReason==FrameLifecycle::ResetReason::None && f5Decision,', update), 'A3 counted decision gate differs'
            assert 'lastGuideSafety.reason == GS::Ready || lastGuideSafety.reason == GS::LowConfidence' in update
            assert 'lastGuideSafety.reason == GS::LowConfidence || lastGuideSafety.confidenceDegraded' in update
        else:
            assert re.search(r'useF5 && submissionProven && !stopped && lastFlowValid && !sceneCut &&\s+'
                             r'lastGuideFrame\.boundaryReason==FrameLifecycle::ResetReason::None,', update), 'Historical counted decision gate differs'
        assert update.count('Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::F5AutoFfx);') == 1
        assert 'F5-AUTO-FFX:' in update
        assert re.search(r'Stall,\s*F5AutoFfx,\s*GlInputWait,\s*GlInputLate,(?:\s*\w+,)*\s*Count', text['OptiScaler/telemetry/LemmylevniMeasure.h'])
        return {'production_predicate_sites': 3, 'counter_sites': 1,
                'counted_only': 'F5, submitted, running, valid flow, no scene cut, no boundary' +
                    (', real depth, Ready/LowConfidence' if 'inline void NoteReset(State& s)' in text[HELPER] else '')}

    def menu():
        engine = block(text['OptiScaler/dlssnr/DlssNr_Menu.cpp'], 'if (engine == 1) {')
        assert engine.index('##F5Exit115') < engine.index('##F5AutoFfx115') < engine.index('##F5AutoFfxPercent115')
        assert 'config->F5AutoFfxPercent=autoFfx?30:0;' in engine
        assert '"Geçiş eşiği##F5AutoFfxPercent115",&autoPercent,10,90,"%%%d",ImGuiSliderFlags_AlwaysClamp' in engine
        return {'inside_engine_1': True, 'enabled_percent': 30, 'slider': [10, 90]}

    def label():
        menu = text['OptiScaler/menu/menu_common.cpp']
        assert 'const auto motionSource=snapshot.estimate.source;' in menu
        assert ('const bool legacyMotion=motionSource==FrameLifecycle::MotionSource::Ffx ||\n' +
                '                    (motionSource==FrameLifecycle::MotionSource::None && config->LegacyFlowEngine.value_or_default()==0);') in menu
        assert 'snapshot.usingF5,legacyMotion,snapshot.mfgEligible)' in menu
        return {'effective_FFX_label': 'Legacy', 'formatter_unchanged': True}

    for name, fn in (('helper_and_project', helper), ('config_default_read_save', config),
                     ('actual_context_integration', context), ('menu_scope_and_values', menu),
                     ('effective_motion_status_label', label)):
        check(name, fn)
    return records


def execute(command, repo, log, env=None):
    run = subprocess.run(command, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         env=env, text=False)
    log.write_bytes(run.stdout)
    return {'command': [str(v) for v in command], 'exit_code': run.returncode,
            'log': str(log), 'log_sha256': sha(run.stdout)}


def units(repo, out, compiler):
    out.mkdir()
    if not (repo / HELPER).exists():
        return {'passed': False, 'missing_feature': HELPER, 'compile_attempted': False,
                'expected_cases': len(UNIT_CASES), 'executed_cases': [],
                'reason': 'The required production policy does not exist at the baseline.'}
    present = (repo / PRESENT).read_text()
    source = Path(__file__).with_name('f5_auto_ffx115.cpp.in').read_text()
    policy116 = (repo / HELPER).is_file() and 'inline void NoteReset(State& s)' in (repo / HELPER).read_text()
    source = ('#define A3_WINDOW_COUNT ' + ('3' if policy116 else '1') + '\n' +
              '#define A3_REJECTED_ARGUMENT ' + ('1' if policy116 else '0') + '\n' + source)
    try:
        fragments = {
            'F5_REQUESTED': block(present, '    bool F5Requested()'),
            'PROVIDER_REQUEST': re.search(r'const bool requestF5 = [^;]+;', present).group(),
            'CUT_DEADLINE': re.search(r'cutDeadline=orderedFg[^;]+;', present).group(),
            'CUT_PREFIX_CONDITION': re.search(r'if\((orderedFg && !usingNative && F5Requested\(\))\) \{', present).group(1),
        }
    except (ValueError, AttributeError) as error:
        return {'passed': False, 'compile_attempted': False, 'executed_cases': [],
                'reason': 'Required actual E2 predicate fragment missing: ' + str(error)}
    for name, value in fragments.items():
        source = source.replace('// @@' + name + '@@', value)
        (out / (name.lower()+'.txt')).write_text(value+'\n')
    unit, binary = out/'policy.cpp', out/'policy'
    unit.write_text(source)
    command = [compiler, '-std=c++20', '-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all',
               '-I'+str(repo/'OptiScaler'), str(unit), '-o', str(binary)]
    compiled = execute(command, repo, out/'compile.log')
    records = []
    if compiled['exit_code'] == 0:
        for name in UNIT_CASES:
            row = execute([str(binary), name], repo, out/(name+'.log'))
            row['case'] = name; records.append(row)
    return {'passed': compiled['exit_code'] == 0 and len(records) == len(UNIT_CASES) and
            all(r['exit_code'] == 0 for r in records), 'compile_attempted': True,
            'compile': compiled, 'expected_cases': len(UNIT_CASES), 'executed_cases': records,
            'predicate_partition_proof': 'For every uint32 engine != 1 the actual guard is false; for engine == 1, percent 0 makes actual UseFfx false.'}


def guide_run(repo, out, source, cases):
    script = Path(__file__).with_name('test_present_guide_safety.py')
    command = [sys.executable, str(script), '--repo', str(repo), '--present', str(source),
               '--out', str(out), '--deterministic-host-timing']
    for name in cases:
        command += ['--case', name]
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1',
           'PYTHONPATH': str(repo/'tests') + os.pathsep + os.environ.get('PYTHONPATH', '')}
    ran = execute(command, repo, out.with_suffix('.log'), env)
    result = out/'results.json'
    return {'run': ran, 'result': json.loads(result.read_text()) if result.exists() else None}


def active116_run(repo, out, compiler):
    """Require the new real-depth, three-window Context transition separately.

    The original 68 disabled cases and their unchanged historical baseline
    still execute through guide_run; this cannot substitute for their guards.
    """
    sys.path.insert(0, str(repo / 'tests'))
    import f5_auto_ffx116_fixture as fixture
    from test_f5_auto_ffx116 import compile_cases
    source, fragments = fixture.context_source(repo, repo / 'tests')
    rendered = fixture.write_unit(out, 'context', source, fragments)
    return compile_cases(repo, rendered, ('a3-three-windows-50',), compiler, True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--baseline', default=BASE)
    parser.add_argument('--compiler', default='c++')
    args = parser.parse_args();repo=args.repo.resolve();out=args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source_before = {p: sha((repo/p).read_bytes()) if (repo/p).exists() else None for p in PRODUCTION+SHARED}
    base_header = out/'baseline-PresentExperimental.h'
    base_header.write_bytes(git(repo, 'show', args.baseline+':'+PRESENT))
    shared = [{'path': p, 'matches': (repo/p).read_bytes() == git(repo, 'show', args.baseline+':'+p)} for p in SHARED]
    legacy_cases = constant_cases(repo/'tests/test_present_guide_safety.py')
    b1_cases = constant_cases(repo/'tests/test_f5_pipelined_guides.py')
    assert len(legacy_cases)==50 and len(b1_cases)==17, 'Existing guide fixture case inventory changed'
    assert len(set(legacy_cases+b1_cases))==67, 'Existing guide case identities overlap'
    closed_cases = legacy_cases+b1_cases+('e2-disabled-stream',)
    policy116 = (repo / HELPER).is_file() and 'inline void NoteReset(State& s)' in (repo / HELPER).read_text()
    report = {'item': 'E2', 'baseline_commit': args.baseline,
              'source_commit': git(repo,'rev-parse','HEAD').decode().strip(),
              'contracts': contracts(repo), 'unit': units(repo,out/'unit',args.compiler),
              'shared_source_checks': shared, 'source_sha256': source_before,
              'baseline_present_sha256': sha(base_header.read_bytes()),
              'windows_executed': False, 'gpu_executed': False, 'game_executed': False,
              'legacy_cases_expected': 50, 'b1_cases_expected': 17,
              'comparison_scope': 'Raw stdout/stderr bytes for every original guide case plus a 1000-frame disabled E2 stream; identical modeled Queue clock in both binaries.'}
    if all(row['matches'] for row in shared):
        baseline = guide_run(repo,out/'baseline',base_header,closed_cases)
        candidate = guide_run(repo,out/'candidate',repo/PRESENT,
                              closed_cases if policy116 else closed_cases+('e2-auto-240',))
        report.update({'baseline_safety': baseline, 'candidate_safety': candidate})
        report['active_policy'] = (active116_run(repo,out/'active-a3',args.compiler) if policy116 else
                                   {'passed': bool((candidate.get('result') or {}).get('passed')),
                                    'case': 'e2-auto-240', 'policy': 'historical 1.1.5'})
        comparisons=[]
        for name in closed_cases:
            old, new = out/'baseline'/(name+'.log'), out/'candidate'/(name+'.log')
            available = old.exists() and new.exists()
            comparisons.append({'case': name, 'available': available,
                                'byte_equal': available and old.read_bytes()==new.read_bytes(),
                                'baseline_sha256': sha(old.read_bytes()) if old.exists() else None,
                                'candidate_sha256': sha(new.read_bytes()) if new.exists() else None})
        report['closed_equality'] = comparisons
        report['b1_legacy_exact'] = all((out/k/'b1-legacy.log').exists() and
            b'legacy_export_reset_motion_depth=10111011101101111011101110111011\n' in (out/k/'b1-legacy.log').read_bytes()
            for k in ('baseline','candidate'))
    else:
        report['error'] = 'A shared production dependency changed; baseline comparison was not run.'
    source_after = {p: sha((repo/p).read_bytes()) if (repo/p).exists() else None for p in PRODUCTION+SHARED}
    report['source_unchanged'] = source_before == source_after
    report['passed'] = (report['source_unchanged'] and all(r['passed'] for r in report['contracts']) and
                        report['unit']['passed'] and all(r['matches'] for r in shared) and
                        bool(report.get('baseline_safety',{}).get('result',{})) and
                        report['baseline_safety']['result']['passed'] and
                        bool(report.get('candidate_safety',{}).get('result',{})) and
                        report['candidate_safety']['result']['passed'] and report['active_policy']['passed'] and report['b1_legacy_exact'] and
                        all(r['byte_equal'] for r in report['closed_equality']))
    (out/'result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'passed':report['passed'],'contracts_passed':sum(r['passed'] for r in report['contracts']),
                      'unit_passed':report['unit']['passed'],
                      'closed_byte_equal':sum(r['byte_equal'] for r in report.get('closed_equality',[])),
                      'closed_expected':len(closed_cases),'source_unchanged':report['source_unchanged'],
                      'result':str(out/'result.json')},ensure_ascii=False))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
