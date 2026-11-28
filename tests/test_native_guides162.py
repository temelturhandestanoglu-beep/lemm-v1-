#!/usr/bin/env python3
"""Replay production post-upscale methods at recording D3D boundaries (no GPU/SDK execution)."""
import argparse,hashlib,json,subprocess,tempfile
from pathlib import Path
from test_present_guide_safety import block
ROOT=Path(__file__).resolve().parents[1]

def run(out):
    source=(ROOT/'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
    stage=(ROOT/'OptiScaler/dlssnr/amd/LegacyFsrStage.cpp').read_text()
    tls_path=ROOT/'OptiScaler/dlssnr/submission/SubmissionTls.h';tls=tls_path.read_text()
    # PostUpscale now allocates under the real per-thread wrapping guard. Extract
    # its declaration and RAII body unchanged; only the D3D boundary stays modeled.
    tls_begin=tls.index('inline thread_local int g_suppressProxyWrap')
    tls_end=tls.index('\n};',tls.index('struct SuppressProxyWrap'))+len('\n};')
    fixture=Path(__file__).with_name('native_guides162_fixture.cpp.in').read_text()
    sections={
        'SUBMISSION_TLS':'namespace DlssNr::Submission {\n'+tls[tls_begin:tls_end]+'\n}',
        'POST_PROOF':block(source,'struct PostGuideSubmission {')+';',
        'POST':block(source,'    bool PostUpscale('),
        'RENDER_POST':block(source,'        if(nrFirst){',source.index('const UINT64 serialBefore=context->serial;')),
        'STAGE_ALLOCATION':stage[stage.index('        const bool wantsUpscale'):stage.index('        if (!runtime ||')],
        'STAGE_TARGET':block(stage,'        if (in.target)'),
        'STAGE_NONTARGET':stage[stage.index('        if (upscale) Guides(in);'):stage.index('        if (upscale) Guides(in);')+len('        if (upscale) Guides(in);')],
        'WAIT':block(source,'    bool WaitForFrame('),
        'RELEASE':block(source,'    void ReleaseBackBuffer('),
        'TIMEOUT':block(source,'    void TimedOut('),
        'BEFORE_RESIZE':block(source,'    void BeforeResize()'),
        'RESET_PREFIX':source[source.index('    void ResetSize()'):source.index('        // ResetSize is reached')],
        'FOLLOW':block(source,'inline bool Follow('),
        'ADMISSION':source[source.index('        bool previousFrameReady=false;'):source.index('        const bool useLayers=')],
        'SELECT':block(source,'    bool CanUseNativeGuides(') if '    bool CanUseNativeGuides(' in source else '',
        'RESUME':block(source,'    bool Resume()'),
        'WAIT_POST':block(source,'    bool WaitForPost(') if '    bool WaitForPost(' in source else 'bool WaitForPost(DWORD=4000){return true;}',
    }
    fixture='namespace GuideProgress=Lemmylevni::Diagnostics::HostProgress;\nusing GuideDetail=GuideProgress::CoreGuideDetail;\n// @@SUBMISSION_TLS@@\n'+fixture
    for name,value in sections.items():fixture=fixture.replace('// @@'+name+'@@',value)
    # An absent new argument is intentional baseline compatibility, not a replacement implementation.
    if 'bool preferNativeXeFgGuides' in sections['POST']:
        fixture='#define HAS_NATIVE_GUIDES\n'+fixture
    out.mkdir(parents=True,exist_ok=True)
    unit=out/'replay.cpp';unit.write_text(fixture)
    result=subprocess.run(['c++','-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(ROOT/'OptiScaler'),'-include',str(ROOT/'OptiScaler/diagnostics/HostProgress.h'),str(unit),'-o',str(out/'replay')],text=True,capture_output=True)
    (out/'build.log').write_text(result.stdout+result.stderr)
    if result.returncode: print(result.stderr);return 1
    results=[]
    for case in ['retire-export-pair','record-native','record-scaled','leased-resize','busy','removed','false-wake','completed','failed-signal','execute-throw','main-does-not-cover-post','resume-post-busy','native-off','native-on','native-odd','native-anisotropic','native-one','native-stale','native-foreign','native-epoch','native-serial','native-token','native-skipped','native-mismatch','native-missing','native-stretch','post-busy-budget','admission-interleavings','render-skipped-no-stale','queue-change','resize','direct-reset','stage-native','stage-full','stage-nontarget','stage-nontarget-native-request']:
        r=subprocess.run([str(out/'replay'),case],text=True,capture_output=True)
        results.append(dict(case=case,exit=r.returncode,output=r.stdout+r.stderr));print(case,r.returncode,(r.stdout+r.stderr).strip())
    tls_unchanged=tls_path.read_text()==tls
    (out/'results.json').write_text(json.dumps(dict(cases=results,source_sha256=hashlib.sha256(source.encode()).hexdigest(),stage_sha256=hashlib.sha256(stage.encode()).hexdigest(),submission_tls_sha256=hashlib.sha256(tls.encode()).hexdigest(),submission_tls_unchanged=tls_unchanged,production_sections=sections,scope='CPU execution of extracted production methods and submission wrapping guard; D3D and SDK boundaries modeled',gpu=False,sdk=False),indent=2))
    return int(any(r['exit'] for r in results) or not tls_unchanged)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path(tempfile.mkdtemp(prefix='guides162-')));a=p.parse_args();raise SystemExit(run(a.out))
