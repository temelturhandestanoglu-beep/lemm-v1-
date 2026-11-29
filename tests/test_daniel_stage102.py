#!/usr/bin/env python3
"""Run the real owned-recording and colour preparation flow at controlled DX12 and public carrier boundaries."""
import argparse
import os
import hashlib
import json
from pathlib import Path
import subprocess
from test_lmxxf_own_submit import function

ROOT = Path(__file__).resolve().parents[1]
CASES = ('obs-context','obs-width','obs-copy','convert', 'bind', 'dispatch-throw', 'dispatch-reject', 'observe', 'foreign-exception',
         'restore', 'invalid', 'success', 'unsubstituted', 'output-oom', 'context-throw', 'long-message',
         'busy', 'queue-deferred','api-busy','hooks-unavailable', 'escaped-list', 'receipt-submit', 'queued-frames', 'retain-failure',
         'queued-retention', 'queued-completion', 'queued-unsubmitted', 'fg-busy',
         'queued-signal-failure', 'queued-device-removed', 'queued-discard', 'queued-generation', 'queued-list-reuse',
         'queued-capacity')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--repo', type=Path, default=ROOT)
    parser.add_argument('--case',action='append',choices=CASES)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    core = args.repo / 'OptiScaler'
    backend = (core / 'dlssnr/backend/DanielNrBackend.cpp').read_text()
    encoding = (core / 'dlssnr/amd/ColorEncoding.h').read_text()
    frame = (core / 'dlssnr/amd/AmdPreSr.h').read_text()
    source = Path(__file__).with_suffix('.cpp.in').read_text()
    bridge=(core/'dlssnr/amd/AmdBridge.cpp').read_text()
    def section(start,end):
        i=bridge.index(start)
        return bridge[i:bridge.index(end,i)]
    for marker, body in {
        '@LAST_RECEIPT@': function(backend,'NrFrameReceipt DanielNrBackend::LastReceipt('),
        '@MUST_DISCARD@': function(backend,'bool DanielNrBackend::MustDiscard('),
        '@PUBLISH_DECISION@': section('void PublishFrameDiagnostic(','    try')+'}',
        '@FRAME_DIAGNOSTIC_SCOPE@': function(bridge,'struct FrameDiagnosticScope')+';',
        '@CALL_AND_RECEIPT@': section('            auto* result=runtime->RecordOwned(producer,input,settings);','            if(receipt.failed || discard)'),
        '@RUNTIME_RECORDED@': section('            slot->runtimeRecorded=receipt.cookie','            slot->retained[4]=result;'),
        '@NO_RECORD_DECISION@': function(bridge,'            if(!slot->runtimeRecorded) {'),
        '@FRAME@': function(frame, 'struct Frame') + ';',
        '@CHECK@': function(encoding, 'static void Check('),
        '@ALLOCATION@': function(encoding, 'if (!output || output->GetDesc()'),
        '@SLOT_TYPES@': '\n'.join(function(backend,s)+';' for s in ('struct Workspace {','struct Slot {')),
        '@SLOT_HELPERS@': '\n'.join(function(backend,s) for s in ('Slot* Current()', 'const Slot* Current() const',
            'unsigned LiveJobs() const','bool HasWork() const','bool OwnsList(','void Publish(',
            'void RestoreWorkspaces(', 'bool DestroyContext(')),
        '@FIT@': function(backend, 'bool Fit('),
        '@PREPARE@': function(backend, 'ID3D12Resource* PrepareColour('),
        '@HELPERS@': '\n'.join(function(backend, s) for s in ('bool Texture(', 'DXGI_FORMAT StagingFormat(', 'bool ColourFormat(')),
        '@OWNERSHIP@': '\n'.join(function(backend,s) for s in ('void DanielNrBackend::Submitting(', 'void DanielNrBackend::Submitted(', 'void DanielNrBackend::DiscardRecorded(')),
        '@FIND@': function(backend,'int FindList('),
        '@POLL@': function(backend,'void Poll()'),
        '@RELEASE@': function(backend,'void ReleaseInputs('),
        '@RECORD@': function(backend, 'ID3D12Resource* DanielNrBackend::RecordOwned('),
    }.items():
        source = source.replace(marker, body)
    generated = args.out / 'daniel_stage.cpp'
    exe = args.out / 'daniel_stage'
    generated.write_text(source)
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-pthread', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-pie', '-no-pie',
                    '-I', str(core),'-I',str(args.repo/'tests'), str(generated), '-o', str(exe)], check=True)
    failed = False
    rows = []
    for case in args.case or CASES:
        run = subprocess.run([str(exe), case], text=True, capture_output=True, timeout=15,
                             env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
        output = run.stdout + run.stderr
        (args.out / (case + '.log')).write_text(output)
        print(case, output.rstrip())
        rows.append(dict(case=case,exit_code=run.returncode,output=output))
        failed |= run.returncode != 0
    (args.out/'results.json').write_text(json.dumps(dict(passed=not failed,cases=rows,
        source_sha256=hashlib.sha256(backend.encode()).hexdigest(),
        generated_sha256=hashlib.sha256(source.encode()).hexdigest(),
        scope='Production record, submit, fence retirement, context destruction and resource ownership bodies at controlled DX12/FFX boundaries; no game or private host execution.'),indent=2)+'\n')
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
