"""Inspect versioned packages in memory. Never run unpinned executables."""
from pathlib import Path
import hashlib, io, platform, sys, urllib.request, zipfile
print(platform.platform(), sys.version)
for name,version in [('microsoft.direct3d.d3d12','1.621.0'),('amd.asdcompilerplugin','32.0.32029.2010'),('amd.asdcompilerplugin','32.0.21045.29003')]:
    url = f'https://api.nuget.org/v3-flatcontainer/{name}/{version}/{name}.{version}.nupkg'
    print('GET',url)
    data = urllib.request.urlopen(url,timeout=90).read()
    print('SHA256',version,hashlib.sha256(data).hexdigest(),len(data))
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for path in z.namelist():
            if ('x64/' in path and path.endswith(('.exe','.dll'))) or 'LICENSE' in path.upper() or path.endswith('/d3d12.h'):
                print(path,hashlib.sha256(z.read(path)).hexdigest())
                if 'license-code' in path.lower(): print(z.read(path)[:200])
