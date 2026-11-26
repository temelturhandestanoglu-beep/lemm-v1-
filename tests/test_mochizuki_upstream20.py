#!/usr/bin/env python3
"""Run real Mochizuki compatibility code on controlled CPU/file fixtures; no GPU code executes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def body(text, marker):
    start = text.index(marker)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def cache_publication(exe, out):
    """Simultaneous publishers and readers plus recovery from write/rename failures."""
    import resource
    import signal
    directory = out / 'publication'
    directory.mkdir()
    cache = directory / 'concurrent.nrb'

    def command(role):
        return [str(exe), '--cache-worker', role, str(directory)]

    def limit_file_size():
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
        resource.setrlimit(resource.RLIMIT_FSIZE, (4096, 4096))

    subprocess.run(command('initial'), check=True)
    prior = cache.read_bytes()
    subprocess.run(command('once'), preexec_fn=limit_file_size, check=True)
    partial_clean = cache.read_bytes() == prior and set(directory.iterdir()) == {cache}
    subprocess.run(command('once'), check=True)
    retry_after_write = cache.read_bytes() != prior
    cache.unlink()
    cache.mkdir()
    blocker = cache / 'keep'
    blocker.write_bytes(b'occupied target')
    subprocess.run(command('once'), check=True)
    rename_clean = blocker.read_bytes() == b'occupied target' and set(directory.iterdir()) == {cache}
    blocker.unlink()
    cache.rmdir()
    subprocess.run(command('initial'), check=True)
    retry_after_rename = cache.read_bytes() == prior
    sentinel = directory / 'concurrent.nrb.tmp'
    sentinel.write_bytes(b'other writer')
    occupied = directory / 'concurrent.nrb.tmp.0'
    occupied.mkdir()
    marker = occupied / 'data'
    marker.write_bytes(b'unfinished writer')

    roles = ('writer-a', 'writer-b', 'reader')
    workers = {role: subprocess.Popen(command(role)) for role in roles}
    try:
        deadline = time.monotonic() + 20
        while not all((directory / (role+'.ready')).exists() for role in roles):
            if time.monotonic() >= deadline or any(proc.poll() is not None for proc in workers.values()):
                raise RuntimeError('cache workers failed to start')
            time.sleep(0.01)
        (directory / 'start').touch()
        exits = {role: proc.wait(timeout=40) for role, proc in workers.items()}
    finally:
        for proc in workers.values():
            if proc.poll() is None:
                proc.kill()
            proc.wait()
    owned_only = (sentinel.is_file() and sentinel.read_bytes() == b'other writer' and marker.is_file()
                  and marker.read_bytes() == b'unfinished writer')
    expected = {cache, sentinel, occupied, directory / 'start', *(directory / (r+'.ready') for r in roles)}
    return dict(passed=partial_clean and retry_after_write and rename_clean and retry_after_rename and owned_only
                and set(directory.iterdir()) == expected and all(code == 0 for code in exits.values()),
                write_failure_clean=partial_clean, write_retry=retry_after_write, rename_failure_clean=rename_clean,
                rename_retry=retry_after_rename, foreign_temp_preserved=owned_only, exits=exits,
                writer_processes=2, writer_threads=4, publications=384, reads=512)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--group', choices=['pal', 'aco'], default='pal')
    args = parser.parse_args()
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error('--out must be empty; retained ACO caches are not a fresh test run')
    out.mkdir(parents=True, exist_ok=True)
    source = ROOT / f'tests/mochizuki_{args.group}20.cpp'
    headers = [ROOT / 'third_party/mochizuki/windows/src/core/nr_pal_binary.hpp',
               ROOT / 'third_party/mochizuki/windows/src/core/nr_path_u8.hpp',
               ROOT / 'tests/mochizuki_pal20_fixtures.hpp']
    if args.group == 'aco':
        headers += [ROOT / f'third_party/mochizuki/windows/src/core/{n}' for n in
                    ['nr_aco_push.hpp', 'nrvk.hpp', 'nr_pipeline_binary.hpp', 'nr_driver_identity.hpp', 'nr_build_cfg.hpp', 'nr_log.hpp']]
        host = ROOT / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'
        text = host.read_text()
        actual = 'namespace host_contract {\nusing HRESULT = int32_t; constexpr HRESULT S_OK=0;\n'
        actual += body(text, 'struct NrError : std::runtime_error') + ';\n'
        actual += body(text, 'NrError::Kind KindOf(VkResult r)') + '\n'
        actual += body(text, 'NrError::Kind KindOf(const std::exception& e)') + '\n}\n'
        (out / 'mochizuki_kindof_actual.hpp').write_text(actual)
        graph = ROOT / 'third_party/mochizuki/windows/src/core/nr_graph.cpp'
        graph_text = graph.read_text()
        create = body(graph_text, 'void NrSession::create_kernels(')
        select = create[create.index('        std::string p = spv_dir'):create.index('        if (d.kern.rfind("fswindsp"')]
        start = create.index('else if (d.kern == "vitattn")') + len('else ')
        branch = create[start:create.index(';', start) + 1]
        (out / 'mochizuki_vit_graph_actual.hpp').write_text(body(graph_text, 'struct PushVAttn {') + ';\n' + """
inline nrvk::Kernel create_vit_graph_kernel(nrvk::Context& ctx, const std::string& spv_dir,
                                             bool chained, bool device_address) {
    struct { std::string kern="vitattn"; } d;
    nrvk::Buffer act{},wgt{};
    act.address=device_address ? 0x1000u : 0u;
    act.handle=reinterpret_cast<VkBuffer>(50);
    wgt.handle=reinterpret_cast<VkBuffer>(51);
    std::set<std::string> chain;
    if(chained) chain.insert(d.kern);
    std::map<std::string,nrvk::Kernel> kern;
    constexpr bool NR_TCHAIN_TILES=true;
""" + select + branch + '\nreturn std::move(kern.at(d.kern));\n}\n')
        headers.extend([host, graph])
        headers.append(ROOT / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiCompilerFallback.h')
    rows = []
    for stamp in (['build-a', 'build-b'] if args.group == 'aco' else ['pal']):
        exe = out / stamp
        command = [os.environ.get('CXX', 'g++'), '-std=c++20', '-O1', '-g', '-Wall', '-Wextra',
                   '-Wno-missing-field-initializers', '-Wno-misleading-indentation',
                   '-fsanitize=undefined', '-fno-sanitize-recover=all', '-DNR_INT4=1',
                   '-DNR_BUILD_STAMP="' + stamp + '"', '-I' + str(ROOT), '-I' + str(out),
                   '-I' + str(ROOT / 'third_party/mochizuki/windows/src/core'),
                   '-I' + str(ROOT / 'external/vulkan/include'), str(source), '-o', str(exe)]
        if args.group == 'aco':
            command.insert(1, '-pthread')
        compiled = subprocess.run(command, capture_output=True, text=True)
        (out / (stamp + '-compile.log')).write_text(compiled.stdout + compiled.stderr)
        run_command = [str(exe)] + ([str(out / (stamp + '-files'))] if args.group == 'aco' else [])
        run = subprocess.run(run_command, capture_output=True, text=True) if compiled.returncode == 0 else None
        output = run.stdout + run.stderr if run is not None else compiled.stdout + compiled.stderr
        (out / (stamp + '-run.log')).write_text(output)
        rows.append(dict(stamp=stamp, compile_command=command, compile_exit=compiled.returncode,
                         run_exit=run.returncode if run is not None else None,
                         cache_files=[line[6:] for line in output.splitlines() if line.startswith('CACHE ')]))
        print(stamp + ':\n' + output, end='')
    build_cache_separated = args.group != 'aco' or bool(rows[0]['cache_files'] and rows[1]['cache_files'] and
        not set(rows[0]['cache_files']).intersection(rows[1]['cache_files']))
    if args.group == 'aco':
        print(('PASS' if build_cache_separated else 'FAIL') + ' build identity invalidates ACO import cache')
    publication = {}
    if args.group == 'aco' and all(row['run_exit'] == 0 for row in rows):
        publication = cache_publication(out / 'build-a', out)
        print(('PASS' if publication['passed'] else 'FAIL') + ' concurrent cache publication and failure recovery')
    report = dict(group=args.group, passed=all(row['run_exit'] == 0 for row in rows) and build_cache_separated
                  and (args.group != 'aco' or publication.get('passed', False)),
                  publication=publication, results=rows, build_cache_separated=build_cache_separated,
                  sources={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in [source, *headers, Path(__file__)]},
                  scope='Actual PAL parser/splice and ACO file/import/cache flow; synthetic ELF/SPIR-V and substituted Vulkan driver boundary, never executed on GPU',
                  windows_executed=False, gpu_executed=False)
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
