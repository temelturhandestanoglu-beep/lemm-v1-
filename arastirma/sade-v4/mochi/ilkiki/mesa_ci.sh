#!/usr/bin/env bash
# Research-only, x86-64 Debian 13 container. Run from repository root.
# bash mesa_ci.sh /tmp/lab deps && bash mesa_ci.sh /tmp/lab driver
# Run host build separately. Then bash mesa_ci.sh /tmp/lab probe
# Source /tmp/lab/env.sh before any experiments.
set -euo pipefail
repo=$(pwd -P)
mo=$repo/arastirma/sade-v4/mochi
lab=$(realpath -m "${1:?expected an absolute experiment path outside checkout}")
mode=${2:-all}
[[ -f $mo/mesa32.py && -f $mo/compute_limits.py && -f $mo/wavecheck.py ]]
[[ $lab != / && $lab != "$repo" && $lab != "$repo/"* && $lab =~ ^/[a-zA-Z0-9_./-]+$ ]]
[[ $(uname -m) == x86_64 ]]
drv=out/src/gallium/targets/lavapipe/libvulkan_lvp.so
mkdir -p "$lab"
cd "$lab"

# Verify archives against the existing research pins before extraction.
fetch_verified() {
    local dest=$1 pin=$2 url
    shift 2
    if [[ -f $dest ]] && echo "$pin  $dest" | sha256sum -c -; then return 0; fi
    for url in "$@"; do
        if curl -fsSL --proto '=https' --retry 2 --connect-timeout 15 --max-time 240 -o "$dest.part" "$url" &&
           echo "$pin  $dest.part" | sha256sum -c -; then
            mv "$dest.part" "$dest"
            return 0
        fi
    done
    echo "Missing or unverified archive $dest" >&2
    return 1
}

install_deps() {
    export DEBIAN_FRONTEND=noninteractive
    apt-get -o Acquire::Retries=4 update -qq
    apt-get -o Acquire::Retries=4 install -y --no-install-recommends \
        ca-certificates curl git xz-utils zstd unzip g++ make pkg-config bison flex libfl-dev \
        python3 python3-numpy python3-mako python3-ply python3-yaml python3-packaging \
        python3-setuptools meson ninja-build libdrm-dev libexpat1-dev zlib1g-dev libzstd-dev \
        libelf-dev libxml2-dev libffi-dev libedit-dev libz3-dev libtinfo6 \
        libvulkan-dev glslang-tools spirv-tools vulkan-validationlayers
    mkdir -p downloads deps
    local pkg name pin section loc
    for pkg in libllvm20 llvm-20 llvm-20-dev; do
        name=${pkg}_20.1.2-0ubuntu1~24.04.3_amd64.deb
        section=universe
        if [[ $pkg == libllvm20 ]]; then section=main; fi
        loc=pool/$section/l/llvm-toolchain-20/$name
        pin=$(awk -v deb="$name" '$2==deb {print $1}' "$mo/DEPS.md")
        [[ $pin =~ ^[[:xdigit:]]{64}$ ]]
        fetch_verified "downloads/$name" "$pin" \
            "https://archive.ubuntu.com/ubuntu/$loc" \
            "https://snapshot.ubuntu.com/ubuntu/20260701T000000Z/$loc" \
            "https://launchpad.net/ubuntu/+archive/primary/+files/$name"
        dpkg-deb -x "downloads/$name" deps
    done
    cat > deps.sh <<'EOF'
_llvm_root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)/deps/usr
export PATH="$_llvm_root/lib/llvm-20/bin:$PATH"
export LLVM_CONFIG="$_llvm_root/lib/llvm-20/bin/llvm-config"
export LD_LIBRARY_PATH="$_llvm_root/lib/x86_64-linux-gnu:$_llvm_root/lib/llvm-20/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export LIBRARY_PATH="$_llvm_root/lib/llvm-20/lib:$_llvm_root/lib/x86_64-linux-gnu${LIBRARY_PATH:+:$LIBRARY_PATH}"
unset _llvm_root
EOF
    source "$lab/deps.sh"
    echo "4b93481bd1c9d42c0951275dd275d4a9d30db78c309ae2cc0405669bc6dbbf8a  deps/usr/lib/x86_64-linux-gnu/libLLVM.so.20.1" | sha256sum -c -
    [[ $(llvm-config --version) == 20.1.2 ]]
    llvm-config --version --includedir --libdir --link-shared --libs native core executionengine mcjit
    meson --version
    glslangValidator --version
}

compile_driver() {
    local jobs=${MESA_BUILD_JOBS:-4}
    fetch_verified mesa-25.2.8.tar.xz 097842f3e49d996868b38688db87b006f7d4541e93ce86d2f341d8b3e7be7c93 \
        https://archive.mesa3d.org/mesa-25.2.8.tar.xz \
        https://archive.mesa3d.org/older-versions/25.x/mesa-25.2.8.tar.xz
    [[ ! -d mesa-25.2.8 && ! -e out ]]
    tar -xf mesa-25.2.8.tar.xz
    mkdir -p "large/$(dirname "$drv")"
    python3 -B "$mo/mesa32.py" "$lab/mesa-25.2.8" > source-pins.json
    # Apply both source transformations before the build. Only the final ICD is used.
    python3 -B "$mo/compute_limits.py" "$lab/mesa-25.2.8" source-pins.json > large/source-pins.json
    meson setup out mesa-25.2.8 --prefix="$lab/local" --wrap-mode=nofallback \
        -Dbuildtype=plain -Doptimization=0 -Db_ndebug=true -Dplatforms=[] \
        -Dvulkan-drivers=swrast -Dgallium-drivers=llvmpipe -Dglx=disabled \
        -Dopengl=false -Degl=disabled -Dgles1=disabled -Dgles2=disabled -Dgbm=disabled \
        -Dgallium-va=disabled -Dgallium-vdpau=disabled -Dllvm=enabled \
        -Dshared-llvm=enabled -Dvideo-codecs=[] -Dbuild-tests=false
    ninja -j "$jobs" -C out "${drv#out/}" > ninja.log 2>&1 || { tail -n 120 ninja.log; return 1; }
    tail -n 3 ninja.log
    cp "$drv" "large/$drv"
    sha256sum "large/$drv" large/source-pins.json > checksums
}

validate_buffers() {
    local d="$lab/range" k
    mkdir -p "$d"
    for k in direct shared; do
        opts=()
        if [[ $k == shared ]]; then opts=(-DSHARED_PROBE=1); fi
        glslangValidator --target-env vulkan1.2 "${opts[@]}" --vn "probe_$k" -o "$d/$k.h" "$mo/range_probe.comp"
        glslangValidator --target-env vulkan1.2 "${opts[@]}" -o "$d/$k.spv" "$mo/range_probe.comp"
        spirv-val --target-env vulkan1.2 "$d/$k.spv"
    done
    # Relocate only the private ICD prefix in the isolated probe, preserving its strict guard.
    python3 -B - "$mo/range_probe.cpp" "$d/range_probe.cpp" "$lab/" <<'PY'
from pathlib import Path
import sys
s = Path(sys.argv[1]).read_text()
old = '/workspace/scratch/mochi40/'
if s.count(old) != 1:
    raise SystemExit("unknown range_probe path guard")
Path(sys.argv[2]).write_text(s.replace(old,sys.argv[3]))
PY
    g++ -std=c++20 -O2 -Wall -Wextra -Wno-missing-field-initializers \
        -I"$d" "$d/range_probe.cpp" -l:libvulkan.so.1 -o "$d/range_probe"
    python3 -B - "$mo" "$lab" <<'PY'
import os, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import wavecheck as w
lab=Path(sys.argv[2])
so=lab/'large'/w.DRIVER
pin=w.sha(so)
root=lab/'range'
out=Path(tempfile.mkdtemp(prefix='run-',dir=root))
env=w.environment(lab,so,out)
for key in ('VK_INSTANCE_LAYERS','VK_LAYER_ENABLES'):
    env.pop(key,None)
env.update(TMPDIR=str(out),XDG_RUNTIME_DIR=str(out))
logs=[]
for i in range(2):
    p=subprocess.run([root/'range_probe'], env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (out/f'probe{i}.log').write_text(p.stdout)
    print(p.stdout,flush=True)
    w.require(p.returncode==0 and p.stdout.splitlines()[-1]=='PASS range_probe validation_errors=0 validation_warnings=0','range probe')
    logs.append(p.stdout)
w.require(logs[0]==logs[1] and w.sha(so)==pin,'range probe mismatch')
w.environment(lab,so,root)
PY
    mkdir -m 700 -p "$lab/runtime"
    cat > env.sh <<'EOF'
_sade_lab=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
source "$_sade_lab/deps.sh"
export LP_NATIVE_VECTOR_WIDTH=1024 LP_NUM_THREADS=2 NR_RDX_DIRECT_READBACK=1 GALLIVM_PERF=no_aos_sampling
export VK_DRIVER_FILES="$_sade_lab/range/icd.json" VK_ICD_FILENAMES="$_sade_lab/range/icd.json"
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
export MESA_SHADER_CACHE_DIR="$_sade_lab/cache" XDG_RUNTIME_DIR="$_sade_lab/runtime"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
unset _sade_lab
EOF
}

driver() {
    source "$lab/deps.sh"
    if [[ ! -f checksums ]]; then compile_driver; fi
    sha256sum -c checksums
    ldd "large/$drv"
    validate_buffers
}

probe() {
    source "$lab/env.sh"
    sha256sum -c checksums
    python3 -B "$mo/wavecheck.py" "$lab/large"
}

case "$mode" in
    deps) install_deps ;;
    driver) driver ;;
    probe) probe ;;
    all) install_deps; driver ;;
    *) echo 'Use deps, driver, probe or all' >&2; exit 2 ;;
esac
