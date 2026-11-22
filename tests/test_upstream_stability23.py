"""Execute exact production stability decisions with controlled API failures.

Portable CPU regressions only: no Windows, GPU, game, or Streamline execution is
claimed. Source slices, whole source snapshots, hashes and each process result
are retained in --out. The factory captures, FGPresent timing decision and Vulkan
overlay decision bodies come from production, not a fixture reimplementation.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def masked(text):
    return re.sub(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'',
                  lambda m: ''.join('\n' if c == '\n' else ' ' for c in m[0]), text)


def end_pair(text, start, left='{', right='}'):
    clean = masked(text)
    assert clean[start] == left
    depth = 1
    for pos in range(start + 1, len(clean)):
        depth += (clean[pos] == left) - (clean[pos] == right)
        if depth == 0:
            return pos + 1
    raise ValueError('unclosed production block')


class Extractor:
    def __init__(self, repo, revision=None):
        self.repo, self.sources, self.ranges, self.revision = repo, {}, [], revision

    def source(self, path):
        if path not in self.sources:
            self.sources[path] = (subprocess.check_output(['git', '-C', str(self.repo), 'show',
                                  f'{self.revision}:{path}']) if self.revision
                                  else (self.repo / path).read_bytes())
        return self.sources[path].decode()

    def save(self, path, label, start, end):
        text = self.source(path)
        selected = text[start:end]
        raw = selected.encode()
        self.ranges.append(dict(source=path, label=label, start_byte=len(text[:start].encode()),
                                end_byte_exclusive=len(text[:end].encode()),
                                sha256=hashlib.sha256(raw).hexdigest()))
        return selected

    def function(self, path, marker):
        text = self.source(path)
        assert text.count(marker) == 1, f'ambiguous function marker {marker}'
        start = text.index(marker)
        end = end_pair(text, text.index('{', start))
        return self.save(path, marker, start, end)

    def if_statement(self, path, start, label):
        text = self.source(path)
        condition = text.index('(', start)
        after = end_pair(text, condition, '(', ')')
        body = after + len(text[after:]) - len(text[after:].lstrip())
        end = end_pair(text, body) if text[body] == '{' else text.index(';', body) + 1
        return self.save(path, label, start, end)


def prepare_queues(ex):
    blocks = []
    for path, expected in [('OptiScaler/hooks/DxgiFactory_Hooks.cpp', 6),
                           ('OptiScaler/hooks/DxgiFactory_WrappedCalls.cpp', 2)]:
        text = ex.source(path)
        positions = [m.start() for m in re.finditer(r'WithDx12::SetD3D12Objects\(', text)]
        assert len(positions) == expected, f'{path}: review changed capture coverage'
        for pos in positions:
            start = text.rfind('\n        if (', 0, pos) + 1
            assert start > 0 and pos - start < 400, 'capture guard boundary changed'
            block = ex.if_statement(path, start, f'factory-capture-{len(blocks)}')
            assert block.count('WithDx12::SetD3D12Objects(') == 1
            blocks.append(block)
    path = 'OptiScaler/with_dx12/with_dx12.cpp'
    functions = '\n'.join(ex.function(path, marker) for marker in [
        'void WithDx12::UpdateStateObjects(', 'void WithDx12::SetD3D12Objects(',
        'bool WithDx12::PrepareD3D12ForD3D11(',
        'ID3D12Device* WithDx12::GetD3D12Device()',
        'ID3D12CommandQueue* WithDx12::GetD3D12CommandQueue()'])
    wrappers = '\n'.join(f'void Capture{i}() {{\n{block}\n}}' for i, block in enumerate(blocks))
    wrappers += '\nusing CaptureFn=void(*)();\nCaptureFn captures[]{' + ','.join(
        f'Capture{i}' for i in range(len(blocks))) + '};\n'
    return {'@WITH_DX12@': functions, '@CAPTURE_BLOCKS@': wrappers}, [
        f'queue-{i}-{mode}' for i in range(8) for mode in ('nested', 'outer')]


def prepare_timing(ex):
    path = 'OptiScaler/hooks/FG_Hooks.cpp'
    text = ex.source(path)
    function_start = text.index('HRESULT FGHooks::FGPresent(')
    marker = '    if (fg != nullptr && willPresent && fg->IsActive() && !fg->IsPaused())'
    start = text.index(marker, function_start)
    block = ex.if_statement(path, start, 'FGPresent-timing-outer-block')
    return {'@TIMING_BLOCK@': block}, [
        'timing-interop-native12', 'timing-interop-dx11', 'timing-interop-wrapper',
        'timing-native12', 'timing-native-vulkan', 'timing-native-wrapper',
        'timing-inactive', 'timing-test-present', 'timing-native-wrapper-repeated',
        'timing-interop-null-context']


def prepare_vulkan(ex):
    path = 'OptiScaler/menu/menu_overlay_vk.cpp'
    text = ex.source(path)
    start = text.index('static ', text.index('static bool _isInited'))
    start = text.index('static ', start + len('static '))
    end = text.index('// imgui stuff', start)
    globals_block = ex.save(path, 'overlay-lifetime-and-queue-globals', start, end)
    match = re.search(r'^(bool|VkResult) MenuOverlayVk::QueuePresent\(', text, re.M)
    assert match, 'QueuePresent return declaration changed'
    function = ex.function(path, match[0])
    hook_path = 'OptiScaler/hooks/Vulkan_Hooks.cpp'
    hook = ex.source(hook_path)
    hook_start = hook.index('static VkResult hkvkQueuePresentKHR(VkQueue queue, const VkPresentInfoKHR* pPresentInfo)\n{')
    hook_end = end_pair(hook, hook.index('{', hook_start))
    tail_start = hook.index('    // render menu if needed', hook_start, hook_end)
    tail = ex.save(hook_path, 'hkvkQueuePresentKHR-overlay-through-native-return', tail_start, hook_end - 1)
    cleanup = re.search(r'^static (?:void|bool) DestroyVulkanObjectsLocked\([^\n]+\)\n\{', text, re.M)
    declaration = re.search(r'^static (?:void|bool) DestroyVulkanObjectsLocked\([^\n]+;', text, re.M)
    assert cleanup and declaration, 'cleanup extraction boundary changed'
    create_start = text.index('void MenuOverlayVk::CreateSwapchain(')
    create_end = end_pair(text, text.index('{', create_start))
    publish = re.search(r'^    (?:const auto \w+ = )?CreateVulkanObjects\(device, pd, instance, hwnd, pCreateInfo, pSwapchain\);',
                        text[create_start:create_end], re.M)
    assert publish, 'swapchain publication boundary changed'
    return {
        '@MENU_RETURN@': match[1], '@VK_GLOBALS@': globals_block,
        '@ABSENT_GENERATION@': '' if '_menuGeneration' in globals_block else 'static uint64_t _menuGeneration=0;',
        '@QUEUE_PRESENT@': function,
        '@DEVICE_CREATED@': ex.function(path, 'void MenuOverlayVk::DeviceCreated('),
        '@DESTROY_DECL@': ex.save(path, 'cleanup-declaration', declaration.start(), declaration.end()),
        '@DESTROY_LOCKED@': ex.function(path, cleanup[0]),
        '@HOOK_TAIL@': tail,
        '@CREATE_TAIL@': ex.save(path, 'CreateSwapchain-creation-result-publication', create_start + publish.start(), create_end - 1),
    }, ['vk-normal', 'vk-disabled', 'vk-foreign-swapchain', 'vk-wait-error',
        'vk-end-error', 'vk-end-retry', 'vk-submit-retry', 'vk-reset-error',
        'vk-wait-lost', 'vk-pool-lost', 'vk-begin-lost', 'vk-end-lost',
        'vk-reset-lost', 'vk-submit-lost', 'vk-wait-pending-error',
        'vk-null-fence', 'vk-submit-fence-oom', 'vk-submit-fence-lost',
        'vk-reentrant-rebuild', 'vk-many-waits', 'vk-cleanup-unconfirmed',
        'vk-submit-unknown', 'vk-reset-partial-error', 'vk-device-recreated',
        'vk-create-rejected-publication', 'vk-create-accepted-publication',
        'vk-create-stale-publication', 'vk-pool-error', 'vk-begin-error',
        'vk-chain-pool', 'vk-chain-begin', 'vk-chain-end', 'vk-chain-reset',
        'vk-chain-submit', 'vk-recoverable-native-out-of-date']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--group', choices=('queues', 'timing', 'vulkan', 'all'), default='all')
    parser.add_argument('--cxx', default='g++')
    parser.add_argument('--source-revision', help='Extract production from this Git revision; fixture stays current')
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error('--out must be absent or empty')
    out.mkdir(parents=True, exist_ok=True)
    groups = ('queues', 'timing', 'vulkan') if args.group == 'all' else (args.group,)
    total, failed = 0, 0
    for group in groups:
        directory = out / group
        directory.mkdir()
        ex = Extractor(repo, args.source_revision)
        replacements, cases = globals()['prepare_' + group](ex)
        template = repo / ('tests/upstream_stability23_vk.cpp.in' if group == 'vulkan'
                           else 'tests/upstream_stability23.cpp.in')
        code = template.read_text()
        markers = tuple(replacements) if group == 'vulkan' else ('@WITH_DX12@', '@CAPTURE_BLOCKS@', '@TIMING_BLOCK@')
        for marker in markers:
            assert code.count(marker) == 1
            code = code.replace(marker, replacements.get(marker, ''))
        generated = directory / 'upstream_stability23.cpp'
        generated.write_text(code)
        snapshot = directory / 'production'
        for path, raw in ex.sources.items():
            target = snapshot / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        revision = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
        manifest = dict(head_revision=revision, source_revision=args.source_revision,
                        group=group, native_gpu_execution=False,
                        sources={p: {'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}
                                 for p, raw in ex.sources.items()}, ranges=ex.ranges,
                        fixture_sha256=hashlib.sha256(template.read_bytes()).hexdigest(),
                        generated_sha256=hashlib.sha256(code.encode()).hexdigest())
        executable = directory / 'upstream_stability23'
        cmd = [args.cxx, '-std=c++20', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
               '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
               '-pthread', '-DUPSTREAM23_' + group.upper(), str(generated), '-o', str(executable)]
        built = subprocess.run(cmd, text=True, capture_output=True)
        (directory / 'compile.log').write_text(built.stdout + built.stderr)
        manifest['compile_command'], manifest['compile_exit'] = cmd, built.returncode
        (directory / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        if built.returncode:
            print(built.stdout + built.stderr)
            return built.returncode
        results = []
        for case in cases:
            done = subprocess.run([str(executable), case], text=True, capture_output=True, timeout=10)
            output = done.stdout + done.stderr
            (directory / (case + '.log')).write_text(output)
            results.append(dict(case=case, exit=done.returncode, output=output))
            print(output.rstrip())
            total += 1
            failed += done.returncode != 0
        (directory / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
    print(f'{total-failed}/{total} passed; CPU exact-source extraction, no native GPU execution')
    return int(failed != 0)


if __name__ == '__main__':
    sys.exit(main())
