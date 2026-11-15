#!/usr/bin/env python3
"""Execute the production pre-SR person consumer against real Fast admission proof.

Only the D3D recording boundary is doubled. The test catches using the saved
stack preference to select a first-pass image that a single-result job never
produced; model identity and successful-submit admission remain production code.
"""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class FastPerson(unittest.TestCase):
    def test_current_admitted_pass_count_selects_person_reference(self):
        bridge = (ROOT / 'OptiScaler/dlssnr/amd/AmdBridge.cpp').read_text()
        start = bridge.index('                    const auto& preparedIdentity=deferred->identity;')
        end = bridge.index('                    if(strength>0 && !stabilizerFailed)', start)
        consumer = bridge[start:end]
        code = r'''
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiFastTelemetry.h"
#include "OptiScaler/dlssnr/amd/PresentContinuity.h"
#include <cstdio>
#include "OptiScaler/diagnostics/NrFrameDiagnostics.h"
namespace NrDiag=Lemmylevni::NrDiagnostics;
uint64_t GetTickCount64(){return 101;}
struct ID3D12Resource {};
struct Recorder {
    ID3D12Resource* reference = nullptr;
    ID3D12Resource* final = nullptr;
    unsigned calls = 0;
    template<class... T>
    ID3D12Resource* Record(int, int, ID3D12Resource* first, ID3D12Resource* result, T...) {
        reference = first; final = result; ++calls; return result;
    }
    void Invalidate() {}
};
struct Fixture {
    ID3D12Resource resultImage, firstImage, unwarpedImage, colour, motion, depth;
    struct Frame {
        ID3D12Resource *colour, *motion, *depth;
        bool reset = false;
        operator int() const { return 0; }
    } f{&colour, &motion, &depth};
    struct Deferred {
        AmdPresentExperimental::FrameIdentity identity{1, 1, 2, 3, 8};
        ID3D12Resource *result, *first;
    } storage{{1, 1, 2, 3, 8}, &resultImage, nullptr};
    Deferred* deferred = &storage;
    struct Foveation {
        ID3D12Resource* out;
        ID3D12Resource* Unwarp(int, Frame, ID3D12Resource*, int) { return out; }
    } foveation{&unwarpedImage};
    Foveation* foveationPass = &foveation;
    Recorder recorder;
    Recorder* person = &recorder;
    bool applyModel = true, foveated = false, personWanted = true, personReady = true;
    bool jitteredMotion = false;
    unsigned personPasses = 8;
    int effects = 0, producer = 0, mask = 0, personSettings = 0;
    uint64_t epoch = 1, preSrEpoch = 1, inputAt = 100, preSrHistorySerial = 9, serial = 10;
    ID3D12Resource* preSrHistorySource = &colour;
    ID3D12Resource* preSrHistoryDepth = &depth;
    AmdPresentExperimental::ResidualContinuity preSrHistory{};
    NrDiag::Event submitted;
    bool Consume(const MochizukiNrInfo* proof) {
''' + consumer + r'''
        return true;
    }
};
unsigned failures = 0, cases = 0;
void check(bool ok, const char* why) {
    if (!ok) { ++failures; std::fprintf(stderr, "FAIL %s\n", why); }
}
void run(unsigned method, bool on, unsigned saved, bool available, float strength,
         unsigned observed, bool submitted = true, bool stale = false, bool foveated = false) {
    ++cases;
    Fixture f; f.personPasses = saved; f.foveated = foveated;
    nr::fast::Settings settings;
    settings.on = on; settings.method = method; settings.detail_strength = strength;
    const auto plan = nr::fast::plan(settings, saved, &f, available);
    if (method == 4 && on) check(plan.real_passes() == 1, "Method4 keeps one actual network evaluation");
    // Runtime exports first only for a real multi-pass job; the saved preference
    // alone cannot manufacture one. The current result is always retained.
    f.storage.first = observed > 1 ? &f.firstImage : nullptr;
    DlssNr::MochizukiFast::Telemetry telemetry;
    const auto attempt = telemetry.Begin(100, 8);
    telemetry.Request(attempt, settings); telemetry.Prepared(attempt, plan, 100);
    MochizukiNrInfo info{};
    info.struct_size = sizeof info;
    info.model_identity_flags = MOCHIZUKI_NR_MODEL_RESOLVED;
    info.model_generation = 2; info.model_settings_generation = stale ? 4 : 3;
    telemetry.CopyTo(info);
    check(!f.Consume(&info) && f.recorder.calls == 0, "preparation cannot run person effects before observed work");
    plan.note_recorded(available);
    telemetry.Submitted(attempt, plan, observed, 101, submitted); telemetry.CopyTo(info);
    const bool admitted = submitted && observed && !stale;
    check(f.Consume(&info) == admitted, "consumer still requires current submitted model proof");
    if (admitted) {
        auto* result = foveated ? &f.unwarpedImage : &f.resultImage;
        check(f.recorder.calls == 1, "person recording receives one admitted frame");
        check(f.recorder.final == result, "person output uses the current retained result");
        check(f.recorder.reference == (observed > 1 ? &f.firstImage : result),
              "person reference follows observed passes, not saved stack preference");
    } else check(f.recorder.calls == 0, "missing or stale proof cannot record person effects");
}
int main() {
    for (unsigned saved : {1u, 2u, 8u})
        for (bool available : {false, true})
            for (float strength : {0.f, .25f})
                run(4, true, saved, available, strength, 1);
    run(4, true, 8, true, .25f, 1, true, false, true);
    run(4, true, 8, true, .25f, 1, false);
    run(4, true, 8, true, .25f, 1, true, true);
    run(4, true, 8, true, .25f, 0);
    for (unsigned method : {0u, 3u}) {
        run(method, true, 8, true, .25f, 1);
        run(method, true, 3, false, .25f, 3);
    }
    run(4, false, 3, true, .25f, 3);
    if (!failures) std::printf("PASS %u Fast/person consumer cases; single, fallback, multi-pass and proof gates\n", cases);
    return failures ? 1 : 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            source, binary = temp / 'fast-person.cpp', temp / 'fast-person'
            source.write_text(code)
            build = subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++20', '-O1',
                                    '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined',
                                    '-fno-sanitize-recover=all', '-I', str(ROOT),
                                    str(source), '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, 'HARNESS COMPILE ERROR: ' + build.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            print(result.stdout.strip())


if __name__ == '__main__':
    unittest.main()
