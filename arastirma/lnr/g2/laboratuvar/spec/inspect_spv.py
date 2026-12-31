"""Optional static illustration. No optimized binary is run or linked."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


def inspect(module, mode):
    shader = module.read_bytes()
    options = ["spirv-opt","--target-env=vulkan1.2"]
    if mode:
        options.extend(["--set-spec-const-default-value", f"7:{mode}"])
    options.extend(["--freeze-spec-const","--fold-spec-const-op-composite", "-O", "-", "-o", "-"])
    binary = subprocess.check_output(options, input=shader)
    subprocess.run(["spirv-val", "--target-env", "vulkan1.2", "-"], input=binary, check=True)
    asm = subprocess.check_output(["spirv-dis", "-"], input=binary).decode()
    buffers = sorted(map(int, re.findall(r"OpDecorate %\S+ Binding (\d+)",asm)))
    return dict(source=hashlib.sha256(shader).hexdigest(),
                optimized=hashlib.sha256(binary).hexdigest(), fixed=mode, bindings=buffers,
                conditional=asm.count("OpBranchConditional"), stores=asm.count("OpStore"))


if __name__ == "__main__":
    build = Path(sys.argv[1])
    records = {}
    for case, mode in [("A",None), ("B",5), ("B",6)]:
        module = build/case/"build/runtime/vk/gate32.spv"
        records[case+str(mode or "")] = inspect(module,mode)
    print(json.dumps(records,indent=2))
