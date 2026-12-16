"""Compare two real manifest implementations with the same in-memory folder and reference order.
Usage: python3 -B check_nr_pair.py <patched-product-worktree>  (must have the baseline commit)
"""
import ast
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

BASE = '80a5b85bdaa2525faa8dcd9474da319899d9ee8d'
PATH = 'OptiScaler/dlssnr/backend/mochizuki_runtime/mz_interpose.cpp'
ROOT = Path(sys.argv[1]).resolve()
fixture = (ROOT / 'tests/lemmylevni2/nr_start.py').read_text(encoding='utf-8')
baseline = subprocess.check_output(['git', 'show', BASE + ':' + PATH], cwd=ROOT).decode('utf-8')
candidate = (ROOT / PATH).read_text(encoding='utf-8')

# Use only the shared valid inputs with identical expected results for both versions.
# Candidate-specific rejection checks belong to the full nr_start.py suite.
fixture = (fixture[:fixture.index('    // Duplicate layout')]
           + '    auto unknown = make(Bytes(32, 8), 4);\n'
           + fixture[fixture.index('    // Every nonempty subset'):])
fixture = fixture.replace('    CHECK(scans == 1 && shaderReads == 1);', '')
fixture = fixture.replace(' && scans == 128', '').replace(' && !cacheSetups', '')
fixture = fixture.replace('CHECK(scans == 1 && shaderReads <= 5);', r'''
        CHECK(writes == 1);
        const auto& out = disk.at(L"manifest");
        std::printf("record %zu ", out.size());
        for (unsigned char c : out) std::printf("%02x", unsigned(c));
        std::puts("");''')
fixture = fixture[:fixture.index('with tempfile.TemporaryDirectory()')]
# Read only the C++ test template and extraction markers, without importing or running the script.
tree = ast.parse(fixture)
template, = [ast.literal_eval(n.value) for n in tree.body
             if isinstance(n, ast.Assign) and n.targets[0].id == 'test']
markers, = [ast.literal_eval(n.iter) for n in tree.body if isinstance(n, ast.For)]


def build(tmp, label, source):
    body = template
    for key, first, last in markers:
        start = source.index(first)
        body = body.replace(key, source[start:source.index(last, start)])
    # Same-sized files with no matching hash must all be read in the adversarial case.
    body = body.replace('int main() {', 'int main(int argc, char**) {')
    body = body.replace('Bytes(128+4*i, 4)', 'Bytes(argc > 1 ? 32 : 128+4*i, 4)')
    # In the high-coverage control every distinct file is needed, including the last one.
    # Two names share a module: the first name must still win.
    marker = '    std::printf("checks='
    body = body.replace(marker, r'''
    if (argc == 1) {
        disk.erase(L"manifest");
        Capture::State full;
        reset();
        full.Prewarm();
        for (const File& f : folder.files) full.record(make(disk.at(f.path), 4));
        full.WriteManifest();
        CHECK(writes == 1 && shaderReads == 260 && full.pipelines.size() == 259);
        const auto& out = disk.at(L"manifest");
        std::printf("all-needed reads=%u\nrecord %zu ", shaderReads, out.size());
        for (unsigned char c : out) std::printf("%02x", unsigned(c));
        std::puts("");
    }
''' + marker)
    exe = Path(tmp) / label
    subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-x', 'c++', '-', '-o', str(exe)],
                   input=body, text=True, check=True)
    return exe


def run(exe, args):
    lines = subprocess.check_output([str(exe), *args], text=True, timeout=30).splitlines()
    records = [row for row in lines if row.startswith('record ')]
    if len(records) != (126 if args else 127):
        raise ValueError('incomplete comparison')
    print(exe.name, ', '.join(s for s in lines if not s.startswith('record ')))
    return records


with tempfile.TemporaryDirectory() as tmp:
    a, b = build(tmp, 'base', baseline), build(tmp, 'candidate', candidate)
    for case, args in [('varied-size', []), ('mostly-same-size', ['same'])]:
        print(case)
        before, after = run(a, args), run(b, args)
        if before != after:
            raise ValueError('manifest mismatch')
        print('PASS', len(after), 'identical manifests', sha256('\n'.join(after).encode()).hexdigest())
