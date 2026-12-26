#!/usr/bin/env bash
# Run from a checkout containing the Mochizuki sources. No driver changes.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
core=$PWD/third_party/mochizuki/windows/src/core
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
if [[ ${1:-} != --probe ]]; then
    archive=${1:?expected --probe or local installation ZIP}
    model=${2:-small}
    frames=${3:-4}
    shaders=${4:-"$tmp/dlssnr-amd/shaders/renodx"}
    python3 - "$archive" "$tmp" "$model" <<'PY'
import hashlib, pathlib, re, sys, zipfile
archive, root, model = sys.argv[1:]
name, expected = {
    'small': ('dlssnr-small.bin', '7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33'),
    'silver': ('dlssnr.bin', '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd')
}[model]
target = pathlib.Path(root, 'dlssnr-amd')
target.mkdir()
with zipfile.ZipFile(archive) as z:
    count = 0
    total = 0
    for info in z.infolist():
        if not info.filename.startswith('dlssnr-amd/'):
            continue
        key = info.filename[len('dlssnr-amd/'):]
        if key != name and not re.fullmatch(
                r'(?:shaders-rdna2/(?:runtime/|temporal/)?|shaders/(?:renodx/|runtime/))[a-zA-Z0-9_.-]+\.(?:spv|txt)', key):
            continue
        total += info.file_size
        if total > 512 * 1024**2:
            raise SystemExit('Package exceeds test fixture size limit')
        path = target / key
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as out:
            out.write(z.read(info))
        count += 1
digest = hashlib.sha256((target / name).read_bytes()).hexdigest()
if digest != expected:
    raise SystemExit('Unrecognized standard model: ' + digest)
print('archive assets:', count, name, digest)
PY
    [[ -f "$shaders/renodx_il_sade.spv" ]] || { echo "Missing RenoDX Sade shader in $shaders" >&2; exit 1; }
    if [[ ${SADE_PREPARE_ONLY:-0} == 1 ]]; then echo 'ASSETS_ONLY'; exit 0; fi
fi
for file in "$core/stage_stats.comp" "$core/seq_scrub.comp" "$here/wave32.comp"; do
    stem=$(basename "$file" .comp)
    glslangValidator --target-env vulkan1.3 --vn "mz_$stem" -o "$tmp/$stem.h" "$file"
done
read -ra defs <<< "$(sed -n 's/^set "NR_DEFINES=\(.*\)"\r*$/\1/p' tools/build-mochizuki-runtime.cmd | sed 's@/D@-D@g')"
(( ${#defs[@]} > 0 )) || { echo "Missing NR_DEFINES" >&2; exit 1; }
includes=(-I"$PWD/tests" -I"$core" -I"$tmp")
if [[ -n ${LEMMYLEVNI_VULKAN_HEADERS:-} ]]; then includes+=(-I"$LEMMYLEVNI_VULKAN_HEADERS"); fi
"${CXX:-g++}" -std=c++20 -O0 -DNR_INT4=1 "${defs[@]}" "${includes[@]}" \
    "$here/trained.cpp" "$core/nr_runtime.cpp" "$core/nr_native_plan.cpp" "$core/nr_renodx.cpp" \
    -pthread -ldl -l:libvulkan.so.1 -o "$tmp/trained"
if [[ $1 == --probe ]]; then
    "$tmp/trained" --probe
else
    "$tmp/trained" "$tmp" "$shaders" "$model" "$frames"
fi
