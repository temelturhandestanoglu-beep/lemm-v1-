"""Freeze complete production files and byte-exact selected ranges from Git objects."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

BASE = '8aea4106ee21eb35c82c2190b39242b0308ebc7a'
FG = 'OptiScaler/framegen/nvngx/'
SDK = 'external/nvngx_dlss_sdk/'
WHOLE = [FG + name for name in (
    'DanielSwapchainInterop.cpp DanielSwapchainInterop.h Nvngx_Daniel.cpp Nvngx_Daniel.h '
    'IFGNvngx.h DanielInitRequest.h DanielProviderSession.h DanielNgxBridge.h '
    'DanielEvaluationHealth.h DanielFgCapabilityPolicy.h DanielRuntime.h').split()]
WHOLE += ['OptiScaler/OwnedMutex.h'] + [SDK + name for name in
                                       ['nvsdk_ngx.h', 'nvsdk_ngx_defs.h', 'nvsdk_ngx_params.h']]
RANGES = {
    'host_caller': (FG + 'DanielRuntime.cpp', b'bool IsHostCaller(const void* address)'),
    'present': ('OptiScaler/wrapped/wrapped_swapchain.cpp', b'HRESULT WrappedIDXGISwapChain4::PresentImpl('),
    'present1': ('OptiScaler/wrapped/wrapped_swapchain.cpp', b'HRESULT WrappedIDXGISwapChain4::Present1Impl('),
    'bind': ('OptiScaler/hooks/DxgiFactory_Hooks.cpp', b'static void BindDanielNativeResult('),
    'factory': ('OptiScaler/hooks/DxgiFactory_Hooks.cpp',
                b'result = o_CreateSwapChainForHwnd(realFactory, pDevice, hWnd, &localDesc,'),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--fixtures', type=Path, default=Path(__file__).resolve().parent,
                        help='Pinned fixture directory; default is beside this generator')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError('output must be empty')

    def git(*argv):
        return subprocess.check_output(['git', '-C', str(args.repo), *argv])

    revision = git('rev-parse', args.revision + '^{commit}').decode().strip()
    if revision != BASE:
        raise ValueError('unexpected production revision')
    files = []
    for key, path in [(None, p) for p in WHOLE] + [(k, p) for k, (p, _) in RANGES.items()]:
        blob = git('rev-parse', revision + ':' + path).decode().strip()
        raw = git('cat-file', 'blob', blob)
        start, end = 0, len(raw)
        destination = 'production/' + path
        if key:
            needle = RANGES[key][1]
            if raw.count(needle) != 1:
                raise ValueError(f"ambiguous range {key}")
            start = raw.index(needle)
            if key == 'factory':
                # Walk left past balanced initializers like skipParentWrapping {}.
                depth = 0
                for offset in range(start-1, -1, -1):
                    if raw[offset] == ord('}'):
                        depth += 1
                    elif raw[offset] == ord('{'):
                        if not depth:
                            start = offset
                            break
                        depth -= 1
            brace = raw.index(b'{', start)
            balance, end = 1, brace + 1
            while balance:
                balance += (raw[end] == 123) - (raw[end] == 125)
                end += 1
            if needle not in raw[start:end]:
                raise ValueError(f"range does not contain {key}")
            if key == 'factory' and b'BindDanielNativeResult(*ppSwapChain, pDevice);' not in raw[start:end]:
                raise ValueError("factory call and successful-result binding must share a source block")
            destination = 'ranges/' + key + '.inl'
        selected = raw[start:end]
        target = out / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(selected)
        files.append(dict(output=destination, source=path, blob=blob, start=start,
                          end_exclusive=end, first_line=raw[:start].count(b'\n') + 1,
                          last_line=raw[:end].count(b'\n') + (0 if raw[:end].endswith(b'\n') else 1),
                          source_sha256=digest(raw), sha256=digest(selected)))
    fixture = {}
    here = args.fixtures.resolve()
    for name in ['backend.cpp', 'backend.h', 'driver.cpp', 'seams.cpp', 'seams.h',
                 'runtime_identity.cpp', 'caller_fixture.cpp', 'run-native.ps1', 'verify.py',
                 'test_oracle.py', 'README.md', *sorted(p.relative_to(here).as_posix()
                                                        for p in (here / 'shim').rglob('*.h'))]:
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(here / name, out / name)
        fixture[name] = digest((out / name).read_bytes())
    data = dict(revision=revision, tree=git('rev-parse', revision+'^{tree}').decode().strip(),
                production=files, fixture_sha256=fixture)
    (out / 'source-manifest.json').write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
