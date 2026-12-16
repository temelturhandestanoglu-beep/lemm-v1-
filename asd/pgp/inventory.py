"""Read-only discovery. Never load unpinned binaries."""
import hashlib
import io
import json
import urllib.request
import zipfile


def get(resource, limit=100 << 20):
    with urllib.request.urlopen('https://api.nuget.org/v3-flatcontainer/' + resource,
                                timeout=60) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('package too large')
    return data


if __name__ == '__main__':
    for package in ('amd.asdcompilerplugin', 'microsoft.direct3d.warp'):
        versions = json.loads(get(package + '/index.json', 1 << 20))['versions']
        print('PGP_INDEX', package, versions[-12:])
    for version in ('1.0.23', '1.65535.20-preview'):
        package = 'microsoft.direct3d.warp'
        body = get(f'{package}/{version}/{package}.{version}.nupkg')
        print('PGP_SHA', version, hashlib.sha256(body).hexdigest(), len(body))
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            for item in archive.infolist():
                if '/x64/' in item.filename.lower() and item.filename.lower().endswith('.dll'):
                    print('PGP_FILE', version, item.filename, item.file_size)
