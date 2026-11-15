"""Actual production Stage paired software-Vulkan test. No model/hardware timing claims.
Test-only instrumentation counts transfers, makes preprocess time deterministic,
and uses typed storage descriptors because SwiftShader lacks formatless reads.
"""
from pathlib import Path
import argparse, hashlib, json, os, subprocess

root = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--shaders', type=Path, required=True)
p.add_argument('--out', type=Path, required=True)
p.add_argument('--sanitize-ownership', action='store_true', help='ASAN/UBSAN for the CPU ownership fixture only')
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=True)
source = (root/'third_party/mochizuki/windows/src/core/nr_renodx.cpp').read_text()

def replace(old, new):
    global source
    assert source.count(old) == 1, old
    source = source.replace(old, new)

replace('namespace nr::renodx {\nnamespace {',
        'namespace nr::renodx {\nunsigned fixture_copy_ins = 0, fixture_copy_outs = 0;\nnamespace {')
replace('    return std::chrono::duration_cast<std::chrono::nanoseconds>(\n'
        '               std::chrono::steady_clock::now().time_since_epoch()).count();',
        "    static int64_t tick = 0; return tick += 16'666'667;")
replace('    vkCmdCopyImage(cmd, fr.colour.image, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, m.original.handle,',
        '    ++fixture_copy_ins;\n    vkCmdCopyImage(cmd, fr.colour.image, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, m.original.handle,')
replace('    if (m.decoded_storage) {\n        VkImageCopy out{};',
        '    ++fixture_copy_outs;\n    if (m.decoded_storage) {\n        VkImageCopy out{};')
replace('    bool storage_capable(VkFormat f) {',
        '    bool storage_capable(VkFormat f) {\n'
        '        if (std::getenv("FIXTURE_TYPED") && f == VK_FORMAT_B8G8R8A8_UNORM) return false;')
(a.out/'stage.cpp').write_text(source)

def run(cmd, name, env=None):
    cp = subprocess.run([str(x) for x in cmd], cwd=root, env=env, capture_output=True, text=True)
    (a.out/(name+'.log')).write_text(cp.stdout+cp.stderr)
    print(name, 'exit', cp.returncode, flush=True)
    if cp.returncode:
        print(cp.stdout+cp.stderr)
        raise SystemExit(1)

flags = ['-O1','-g','-fno-omit-frame-pointer','-fsanitize=address,undefined','-no-pie'] if a.sanitize_ownership else ['-O2']
run(['g++','-std=c++20',*flags,'-Iexternal/vulkan/include','-Ithird_party/mochizuki/windows/src/core',
     root/'tests/renodx_sdr_copy_140_ownership.cpp','-o',a.out/'ownership'], 'ownership-compile')
run([a.out/'ownership'], 'ownership', dict(os.environ, ASAN_OPTIONS='detect_leaks=0'))

run(['python',root/'tests/renodx_sdr_copy_140_typed.py',a.shaders,a.out/'typed'], 'typed')
run(['g++','-std=c++20','-O2','-Iexternal/vulkan/include','-Ithird_party/mochizuki/windows/src/core',
     a.out/'stage.cpp',root/'tests/renodx_sdr_copy_140.cpp','-Wl,-l:libvulkan.so.1',
     *['-Wl,--wrap='+name for name in ['vkCreateImageView','vkDestroyImageView','vkCreateDescriptorPool',
       'vkDestroyDescriptorPool','vkAllocateDescriptorSets','vkUpdateDescriptorSets','vkCmdBindDescriptorSets','vkCmdPipelineBarrier']],
     '-o',a.out/'fixture'], 'compile')
env=dict(os.environ, FIXTURE_TYPED='1', VK_ICD_FILENAMES='/usr/lib/chromium/vk_swiftshader_icd.json')
run([a.out/'fixture',a.out/'typed',a.out/'legacy.bin'], 'legacy', dict(env,FIXTURE_LEGACY='1'))
run([a.out/'fixture',a.out/'typed',a.out/'owned.bin'], 'owned', env)
old, new=(a.out/'legacy.bin').read_bytes(),(a.out/'owned.bin').read_bytes()
assert old==new, 'Stage source/proxy/first/final capture differs'
identity={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in
          [root/'third_party/mochizuki/windows/src/core/nr_renodx.cpp',
           root/'third_party/mochizuki/windows/src/core/nr_renodx.hpp',
           root/'third_party/mochizuki/windows/src/core/nr_sdr_borrow.hpp',
           root/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp',
           *sorted((root/'tests').glob('renodx_sdr_copy_140*'))]}
for parent in [a.shaders,a.out/'typed']:
    for f in sorted(parent.rglob('*.spv')):
        identity[str(f)]=hashlib.sha256(f.read_bytes()).hexdigest()
(a.out/'hashes.json').write_text(json.dumps(identity,indent=2)+'\n')
print(f'PASS: {len(old)} identical captured bytes; sha256={hashlib.sha256(old).hexdigest()}')
