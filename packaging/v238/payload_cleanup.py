"""Share one byte-identical INT4 data tree between the weight tool and runtime."""
import hashlib
import json


DUPLICATE = 'compat-model-tools/int4/'
CANONICAL = 'normal/dlssnr-amd/int4/'
INVENTORY_SHA256 = 'e3250a42f5f3ae844c4b69c135a492564d4a116944a0ac3c7ff7eab1c7bf00fe'
ASSETS = 'installer/h024/assets.ps1'


def inventory_digest(records):
    serialized = json.dumps(sorted(records), separators=(',', ':')).encode('ascii')
    return hashlib.sha256(serialized).hexdigest()


def duplicate_rows(manifest):
    rows = {row['path']: row for row in manifest['files']}
    removed = {path: row for path, row in rows.items() if path.startswith(DUPLICATE)}
    records = [(path[len(DUPLICATE):], row['bytes'], row['sha256']) for path, row in removed.items()]
    if inventory_digest(records) != INVENTORY_SHA256:
        raise RuntimeError('INT4 tool data differs from the exact removal inventory')
    routes = {row['source']: row for row in manifest['runtime']}
    if removed.keys() & routes.keys():
        raise RuntimeError('Removed INT4 tool data is required by a runtime route')
    for name, size, digest in records:
        keep = CANONICAL + name
        canonical = rows.get(keep, {})
        route = routes.get(keep, {})
        if ((canonical.get('bytes'), canonical.get('sha256')) != (size, digest) or
                route.get('destination') != 'dlssnr-amd/int4/' + name or route.get('sha256') != digest):
            raise RuntimeError('INT4 runtime data or installation route differs: ' + keep)
    return removed


def remove_copies(tree, removed):
    directory = tree / DUPLICATE
    paths = list(directory.rglob('*'))
    if (directory.is_symlink() or any(path.is_symlink() for path in paths) or
            {p.relative_to(tree).as_posix() for p in paths if p.is_file()} != removed.keys()):
        raise RuntimeError('Staged INT4 tool data inventory differs')
    for name, row in removed.items():
        for prefix in (DUPLICATE, CANONICAL):
            location = tree / (prefix + name[len(DUPLICATE):])
            if (location.resolve() != location or not location.is_file() or
                    hashlib.sha256(location.read_bytes()).hexdigest() != row['sha256']):
                raise RuntimeError('Staged INT4 data differs: ' + str(location))
    # Validate every retained copy before unlinking anything. Never remove the tool executable.
    for name in removed:
        (tree / name).unlink()
    for folder in sorted((path for path in paths if path.is_dir()), reverse=True):
        folder.rmdir()
    directory.rmdir()


def redirect_tool(data):
    before = b"(Join-Path $Package 'compat-model-tools/int4')"
    after = b"(Join-Path $Package 'normal/dlssnr-amd/int4')"
    if data.count(before) != 1:
        raise RuntimeError('INT4 weight-tool data argument missing or ambiguous')
    return data.replace(before, after, 1)


def bind(release):
    # These module objects are private to the 2.3.8 recipe. The sealed standard
    # package remains the exact baseline for all gates and installer scenarios.
    inherited_profile = release.installer_profile
    inherited_stage = release.companion.stage_assets
    inherited_verify = release.verify_delta

    def installer_profile(standard):
        generated, derivation = inherited_profile(standard)
        original = generated[ASSETS]
        generated[ASSETS] = redirect_tool(original)
        derivation[ASSETS].update(profile_fix_sha256=release.digest(original),
                                 after_sha256=release.digest(generated[ASSETS]),
                                 shared_int4_data=dict(removed=DUPLICATE, retained=CANONICAL,
                                                       inventory_sha256=INVENTORY_SHA256))
        return generated, derivation

    def stage_assets(official, tree):
        inherited_stage(official, tree)
        removed = duplicate_rows(release.read(tree / release.MANIFEST))
        remove_copies(tree, removed)

    def verify_delta(manifest, layer):
        removed = duplicate_rows(layer.manifest)
        expected = dict(layer.manifest, files=[row for row in layer.manifest['files'] if row['path'] not in removed])
        return inherited_verify(manifest, layer._replace(manifest=expected))

    release.installer_profile = installer_profile
    release.companion.stage_assets = stage_assets
    release.verify_delta = verify_delta
