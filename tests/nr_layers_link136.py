"""Exercise the production shared C++/HLSL header in two linked translation units."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
header = root / 'OptiScaler/dlssnr/amd/NrLayersCore.h'
with tempfile.TemporaryDirectory() as directory:
    d = Path(directory)
    (d / 'a.cpp').write_text(f'#include "{header}"\nfloat other(){{return Lemmylevni::NrLayers::Compose(1,1,2,true);}}\n')
    (d / 'b.cpp').write_text(f'#include "{header}"\n#include <cassert>\nfloat other();\nint main(){{assert(other()==2); assert(Lemmylevni::NrLayers::Compose(1,0,2,true)==1);}}\n')
    subprocess.run(['g++', '-std=c++20', '-O0', str(d/'a.cpp'), str(d/'b.cpp'), '-o', str(d/'linked')], check=True)
    subprocess.run([str(d/'linked')], check=True)
print('PASS: shared C++/HLSL layer header links across translation units')
