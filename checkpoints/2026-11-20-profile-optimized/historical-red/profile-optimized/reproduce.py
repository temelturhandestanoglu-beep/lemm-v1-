#!/usr/bin/env python3
"""One frozen-source full-profile round-trip probe, without changing the source."""
import ast
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / 'lemmylevni-optimized-alias'
OUT = Path(__file__).resolve().parent
REVISION = '7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(['git', '-C', str(REPO), *args], text=True).strip()


assert git('rev-parse', 'HEAD') == REVISION and not git('status', '--porcelain')
assert not (OUT / 'RESULT.json').exists()
baseline_path = REPO / '.superpowers/sdd/optimized-alias-20261120/cpp-final-green/results.json'
baseline = json.loads(baseline_path.read_text())
assert baseline['passed'] is True
for name, expected in baseline['sources'].items():
    assert digest(REPO / name) == expected, name

# Execute only the existing production-binding generator, before it writes or
# compiles anything. The copied prefix contains the actual extracted methods;
# no parser, serializer, adapter or persistence implementation is reimplemented.
runner = REPO / 'tests/test_mochizuki_model_alias20.py'
parsed = ast.parse(runner.read_text())
main = next(n for n in parsed.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
def assignment_to(node, name):
    return isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)
start = next(i for i, n in enumerate(main.body) if assignment_to(n, 'controls'))
end = next(i for i, n in enumerate(main.body) if assignment_to(n, 'unit'))
namespace = runpy.run_path(str(runner))
exec(compile(ast.Module(body=main.body[start:end], type_ignores=[]), str(runner), 'exec'), namespace)
prefix = namespace['code'].split('// Compile the Network widget and the two RenderMenu blocks', 1)[0]
assert prefix.endswith('}\n') and '@PROFILE_' not in prefix
probe = r'''
static std::string ReadBytes(const fs::path& path) {
    std::ifstream file(path, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(file), {});
}
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    using namespace DlssNr::Appearance;
    Util::root = argv[1];
    if (fs::exists(Util::root)) return 3;
    fs::create_directories(Util::root / "dlssnr-amd");
    std::ofstream(Util::root / "dlssnr-amd/dlssnr.bin") << "owned model-presence sentinel";
    const auto ini = Util::root / "dlssnr-amd.ini";
    const std::string original = "[Network]\r\nModel = OpTiMiZeD ; user preference\r\nReset Warm-up=1\r\n";
    std::ofstream(ini, std::ios::binary) << original;
    Config host;
    host.NrSourceDetail = true;
    MenuAdapter adapter{host, true, {}, {}};
    const lemmy::FileFixture settings{ini.string()};
    const auto before = settings.Read();
    auto captured = adapter.Capture();
    captured.name = "Optimized roundtrip";
    const auto profile = Util::root / "saved-profile.ini";
    lemmy::store::FileOps profileDisk(profile);
    const bool saved = SaveDocument(captured, profileDisk);
    Document loaded;
    std::string error;
    const bool parsed = saved && Parse(ReadBytes(profile), loaded, error);
    std::optional<Document> undo;
    const bool applied = parsed && ApplyDocument(loaded, adapter, undo, error);
    const auto after = settings.Read();
    const auto afterApply = ReadBytes(ini);
    bool restored = false;
    if (undo) {
        const auto previous = *undo;
        restored = ApplyDocument(previous, adapter, undo, error);
    }
    const auto afterUndo = settings.Read();
    std::cout << std::boolalpha
        << "{\"saved\":" << saved << ",\"parsed\":" << parsed
        << ",\"applied\":" << applied << ",\"restored\":" << restored
        << ",\"capture_has_optimized_key\":" << captured.network.contains("Optimized")
        << ",\"profile_has_optimized_key\":" << loaded.network.contains("Optimized")
        << ",\"before_model\":" << before.model
        << ",\"before_optimized\":" << before.optimizedWanted
        << ",\"before_caller_network\":" << callerConfig(before, host).network
        << ",\"after_model\":" << after.model
        << ",\"after_optimized\":" << after.optimizedWanted
        << ",\"after_caller_network\":" << callerConfig(after, host).network
        << ",\"after_undo_optimized\":" << afterUndo.optimizedWanted
        << ",\"after_undo_caller_network\":" << callerConfig(afterUndo, host).network
        << ",\"ini_changed\":" << (afterApply != original) << "}\n";
    if (!saved || !parsed || !applied || !restored || !before.original || !before.optimizedWanted)
        return 2;
    return after.optimizedWanted && afterUndo.optimizedWanted ? 0 : 17;
}
'''
unit = OUT / 'profile-roundtrip-probe.cpp'
unit.write_text(prefix + probe)
exe = OUT / 'profile-roundtrip-probe'
command = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
           '-Wno-misleading-indentation', '-fsanitize=undefined', '-fno-sanitize-recover=all',
           '-I' + str(REPO), '-I' + str(REPO / 'external/nlohmann'), str(unit), '-o', str(exe)]
compiled = subprocess.run(command, capture_output=True, text=True)
(OUT / 'compile.log').write_text(compiled.stdout + compiled.stderr)
run = subprocess.run([str(exe), str(OUT / 'fixture')], capture_output=True, text=True) if compiled.returncode == 0 else None
(OUT / 'run.log').write_text(run.stdout + run.stderr if run else compiled.stdout + compiled.stderr)
observed = json.loads(run.stdout) if run and run.stdout.startswith('{') else {}
reproduced = bool(compiled.returncode == 0 and run and run.returncode == 17
                  and all(observed.get(k) is True for k in ('saved', 'parsed', 'applied', 'restored', 'before_optimized'))
                  and all(observed.get(k) is False for k in ('capture_has_optimized_key', 'profile_has_optimized_key', 'after_optimized', 'after_undo_optimized'))
                  and observed.get('before_caller_network') == 3
                  and observed.get('after_caller_network') == observed.get('after_undo_caller_network') == 0)
assert git('rev-parse', 'HEAD') == REVISION and not git('status', '--porcelain')
record = dict(schema=1, source_revision=REVISION, source_tree=git('rev-parse', 'HEAD^{tree}'),
              source_unchanged=True, reproduced=reproduced, compile_command=command,
              compile_exit=compiled.returncode, run_exit=run.returncode if run else None,
              expected_fixed_contract_exit=0, expected_regression_exit=17, observed=observed,
              generator_sha256=digest(runner), bound_fixture_report_sha256=digest(baseline_path),
              production_sources_sha256=baseline['sources'], generated_source_sha256=digest(unit),
              compile_log_sha256=digest(OUT / 'compile.log'), run_log_sha256=digest(OUT / 'run.log'),
              scope='One ordinary profile SaveDocument/Serialize/Parse/ApplyDocument/Merge/Prepare/Persist/Commit/undo scenario using frozen production methods and existing controlled filesystem/LUT/host-field fixture; no comparison route, Windows product, GPU, model weights or game execution.')
(OUT / 'RESULT.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({key:record[key] for key in ('source_revision','reproduced','compile_exit','run_exit','observed')}))
raise SystemExit(0 if reproduced else 1)
