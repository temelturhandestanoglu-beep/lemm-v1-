#!/usr/bin/env python3
"""Explicit, separately pinned tooling for the unchanged b332 product source."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import types


PRODUCT_REVISION = 'b3327ed3adf1a177d1e7f2fe4b363a048979b1f5'
PRODUCT_TREE = '30a4b2010745cdba37b83b7aa0e6f3aeff0b6e70'
PRODUCT_MANIFEST = '29846929118affebf3cb67f14c7f48d88f383a286900a0af7bf428ac411fb82d'
RECIPE = 'packaging/v2381/recipe.py'
RECIPE_SHA256 = '50c8ff13552259c345f05e43386b21ce79d5f50941a5051bb1283860a3f2d54a'
SOURCE_IDENTITY = 'packaging/h025/rebuild/source_identity.py'
DRIVER = 'packaging/v2381/recovery_driver.py'
CONTRACT = 'packaging/v2381/nr_export_contract.py'
CONTRACT_ORIGIN = '8c2b0df8844597ed96a42302412389263c241d1c'
CONTRACT_SHA256 = 'b2f5286b8a66f0d4f6f15f3f3f4b60cc8fda87311c942a8890d5b7bba0880f6f'
README = 'packaging/v2381/RECOVERY-TOOLING.md'
TOOLS = Path(__file__).resolve().parents[2]
FIELDS = ('build', 'output', 'base_zip', 'base', 'previous', 'official', 'pwsh', 'verified_host')
PHASES = ('standard-assemble', 'nr-assemble', 'int4-arguments', 'matrix', 'x64', 'x86', 'finalize')


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def file_record(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Missing or linked evidence file: ' + str(path))
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return dict(bytes=path.stat().st_size, sha256=digest.hexdigest())


def require_file_hash(path, expected, label):
    identity = file_record(path)
    require(identity['sha256'] == expected, label + ' file hash differs')
    return identity


def git(root, *arguments):
    return subprocess.check_output(['git', '-C', str(root), *arguments])


def verify_checkout(root, revision, files, label):
    require(re.fullmatch('[0-9a-f]{40}', revision) is not None and
            git(root, 'rev-parse', 'HEAD').decode().strip() == revision, label + ' revision differs')
    require(not git(root, 'status', '--porcelain=v1', '--untracked-files=all'), label + ' checkout must be clean')
    identities = {}
    for relative in files:
        identity = file_record(root / relative)
        committed = git(root, 'show', revision + ':' + relative)
        require(identity['sha256'] == hashlib.sha256(committed).hexdigest(), label + ' committed file changed')
        identities[relative] = identity
    return dict(root=str(root), revision=revision,
                tree=git(root, 'rev-parse', revision + '^{tree}').decode().strip(), files=identities)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def verify_product(product):
    product = product.resolve()
    record = verify_checkout(product, PRODUCT_REVISION, (RECIPE, SOURCE_IDENTITY), 'product')
    require(record['tree'] == PRODUCT_TREE, 'product tree differs')
    require_file_hash(product / RECIPE, RECIPE_SHA256, 'product recipe')
    identity = load('v2381_product_source_identity', product / SOURCE_IDENTITY)
    snapshot = identity.source_snapshot(product)
    digest = identity.snapshot_digest(snapshot)
    require(digest == PRODUCT_MANIFEST, 'product full source manifest differs')
    return dict(**record, source_manifest_sha256=digest, source_file_count=len(snapshot['files']))


def verify_tools(revision, driver_sha256):
    require_file_hash(Path(__file__), driver_sha256, 'executed driver')
    record = verify_checkout(TOOLS, revision, (DRIVER, CONTRACT, README), 'tools')
    require_file_hash(TOOLS / CONTRACT, CONTRACT_SHA256, 'NR contract')
    require(hashlib.sha256(git(TOOLS, 'show', CONTRACT_ORIGIN + ':' + CONTRACT)).hexdigest() == CONTRACT_SHA256,
            'NR contract origin differs')
    return dict(**record, executed_external_files=[DRIVER, CONTRACT],
                contract_origin_revision=CONTRACT_ORIGIN)


def attest(args):
    require(args.product_repo != TOOLS, 'Product and tools must use separate worktrees')
    return dict(tools=verify_tools(args.tools_revision, args.driver_sha256), product=verify_product(args.product_repo))


def load_product_recipe(product):
    require_file_hash(product / RECIPE, RECIPE_SHA256, 'product recipe')
    require_file_hash(TOOLS / CONTRACT, CONTRACT_SHA256, 'NR contract')
    # Plain sibling imports must resolve in the product checkout, even though
    # this driver lives in the tools checkout. Each phase uses a fresh -I process.
    sys.path.insert(0, str(product / 'packaging/v2381'))
    recipe = load('v2381_frozen_product_recipe', product / RECIPE)
    contract = load('v2381_external_nr_contract', TOOLS / CONTRACT)
    inherited = recipe.load
    loaded = [recipe, recipe.header]

    def product_load(name, **bindings):
        module = inherited(name, **bindings)
        loaded.append(module)
        if name == 'build':
            contract.bind(module)
        return module

    recipe.load = product_load
    return recipe, loaded


def verify_module_origins(product, recipe, loaded):
    allowed = {(TOOLS / DRIVER).resolve(), (TOOLS / CONTRACT).resolve()}
    pending, seen, origins = [recipe, *loaded, *tuple(sys.modules.values())], set(), {}
    while pending:
        module = pending.pop()
        if not isinstance(module, types.ModuleType) or id(module) in seen:
            continue
        seen.add(id(module))
        filename = getattr(module, '__file__', None)
        if not filename:
            continue
        path = Path(filename).resolve()
        project_code = path.is_relative_to(TOOLS) or path.is_relative_to(product) or (
            'packaging' in path.parts and any(re.fullmatch(r'v\d+', part) for part in path.parts))
        if not project_code:
            continue
        require(path in allowed or path.is_relative_to(product), 'Non-product packaging module origin: ' + str(path))
        if path.is_relative_to(product):
            origins[path.relative_to(product).as_posix()] = file_record(path)
            pending.extend(value for value in vars(module).values() if isinstance(value, types.ModuleType))
    return origins


def matrix_arguments(engine, arguments):
    require('--cases' not in arguments and '--jobs' not in arguments, 'Matrix selection must come from the full original case set')
    return [*arguments, '--cases', *sorted(engine.installer.MATRIX_CASES)]


def verify_matrix_result(engine, package, output, layer, identity):
    engine.finalizer.verify_installer_evidence(output, identity)
    engine.require(engine.release.verify_tree(package, layer) == identity, 'Package changed during the matrix')
    engine.require(engine.release.source_snapshot() == layer.snapshot, 'Product source changed during the matrix')


def locations(args):
    return (args.output / 'standard/Lemmylevni-2.3.8.1-final', args.output / 'Lemmylevni-2.3.8.1-NR-Dahil')


def phase_plan(args):
    standard, package = map(str, locations(args))
    build, output = args.build, args.output
    common = ['--standard', standard, '--package', package]
    lifecycle = ['lifecycle', *common, '--previous', str(args.previous), '--pwsh', str(args.pwsh),
                 '--verified-host-fixture', str(args.verified_host)]
    return {
        'standard-assemble': ['build', '--base-zip', str(args.base_zip), '--core', str(build / 'core'),
            '--nr-runtime-build', str(build / 'nr'), '--host-build', str(build / 'host'),
            '--dxgi-proxy-build', str(build / 'dxgi'), '--d3d9-proxy-build', str(build / 'd3d9'),
            '--opengl32-proxy-build', str(build / 'opengl32'), '--carrier-build', str(build / 'daniel-carrier'),
            '--tests', str(build / 'cpu/results.json'), '--out', standard],
        'nr-assemble': ['assemble', '--standard', standard, '--official-dir', str(args.official), '--out', package],
        'int4-arguments': [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File',
                           'packaging/v238/test_int4_arguments.ps1', package],
        'matrix': ['matrix', *common, '--base', str(args.base), '--pwsh', str(args.pwsh),
                   '--verified-host-fixture', str(args.verified_host), '--out', str(output / 'installer-evidence')],
        'x64': [*lifecycle, '--out', str(output / 'x64-evidence'), '--arch', 'x64'],
        'x86': [*lifecycle, '--out', str(output / 'x86-evidence'), '--arch', 'x86'],
        'finalize': ['finalize', *common, '--installer-evidence', str(output / 'installer-evidence'),
                     '--x64-evidence', str(output / 'x64-evidence'), '--x86-evidence', str(output / 'x86-evidence'),
                     '--out', str(output / 'delivery')],
    }


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write_new(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write('\n')


def inputs(args, source):
    roles = ('core', 'nr', 'host', 'dxgi', 'd3d9', 'opengl32', 'daniel-carrier')
    evidence = {role + '/build-result.json': file_record(args.build / role / 'build-result.json') for role in roles}
    evidence['cpu/results.json'] = file_record(args.build / 'cpu/results.json')
    return dict(schema=1, source=source, arguments={name: str(getattr(args, name)) for name in FIELDS},
                build_evidence=evidence, phase_order=list(PHASES))


def phase_outputs(args):
    standard, package = locations(args)
    files = [standard / name for name in ('BUILD-INFO.json', 'SOURCE_REVISION.txt',
              'installer/release-manifest.json', 'installer/critical-files.txt')]
    files += [package / name for name in ('BUILD-INFO.json', 'SOURCE_REVISION.txt',
               'installer/release-manifest.json', 'installer/critical-files.txt')]
    files += [args.output / directory / name for directory in ('installer-evidence', 'x64-evidence', 'x86-evidence')
              for name in ('results.json', 'receipt.json', 'verified-host-fixture.json')]
    files += [args.output / 'int4-arguments.json', args.output / 'delivery/delivery-receipt.json']
    return {path.relative_to(args.output).as_posix(): file_record(path) for path in files if path.exists()}


def execute_phase(args):
    before = attest(args)
    run_input = read(args.output / 'tooling-inputs.json')
    require(run_input == inputs(args, before), 'Phase inputs differ from the frozen tooling run')
    for phase in PHASES[:PHASES.index(args.phase)]:
        prior = read(args.output / 'tooling-phases' / (phase + '.json'))
        require(prior.get('passed') is True and prior.get('source_before') == before,
                'Prior phase missing or bound to different source: ' + phase)
    receipt = dict(schema=1, phase=args.phase, passed=False, source_before=before,
                   input_receipt=file_record(args.output / 'tooling-inputs.json'), outputs_before=phase_outputs(args))
    try:
        command = phase_plan(args)[args.phase]
        recipe, loaded = load_product_recipe(args.product_repo)
        selection = 'build' if args.phase == 'standard-assemble' else (
            'test_nr_submit' if args.phase in ('matrix', 'x64', 'x86') else 'nr_submit')
        engine = recipe.component(selection)
        verify_module_origins(args.product_repo, recipe, loaded)
        if args.phase == 'matrix':
            standard, package = locations(args)
            layer = engine.release.open_layer(standard)
            identity = engine.release.verify_tree(package, layer)
            command = matrix_arguments(engine, command)
        receipt['command'] = command
        if args.phase == 'int4-arguments':
            with (args.output / 'int4-arguments.json').open('xb') as stream:
                subprocess.run(command, cwd=args.product_repo, stdout=stream, check=True)
            report = read(args.output / 'int4-arguments.json')
            require(report.get('Passed') is True and report.get('PowerShellExpressionsExecuted') is True,
                    'Original INT4 PowerShell evidence failed')
        else:
            sys.argv = [str(args.product_repo / RECIPE), *command]
            result = recipe.main()
            require(result in (None, 0), 'Original recipe returned failure')
        if args.phase == 'matrix':
            verify_matrix_result(engine, package, args.output / 'installer-evidence', layer, identity)
        receipt['product_module_origins'] = verify_module_origins(args.product_repo, recipe, loaded)
        after = attest(args)
        require(after == before, 'Product source or tooling changed during the phase')
        require(inputs(args, after) == run_input, 'Original build evidence changed during the phase')
        receipt.update(source_after=after, outputs_after=phase_outputs(args), passed=True)
    except BaseException as error:
        receipt['error'] = str(error)
        raise
    finally:
        write_new(args.output / 'tooling-phases' / (args.phase + '.json'), receipt)


def child_command(args, phase):
    return [sys.executable, '-I', '-B', str(Path(__file__).resolve()),
            '--tools-revision', args.tools_revision, '--driver-sha256', args.driver_sha256,
            '--product-repo', str(args.product_repo), '--phase', phase,
            *(str(getattr(args, name)) for name in FIELDS)]


def delivery_binding(args):
    receipt_path = args.output / 'delivery/delivery-receipt.json'
    receipt = read(receipt_path)
    require(all(receipt.get(field) == PRODUCT_REVISION for field in
                ('source_revision', 'binary_source_revision', 'installer_source_revision')),
            'Final delivery changed product source identity')
    require(receipt.get('source_manifest_sha256') == PRODUCT_MANIFEST, 'Final delivery source manifest differs')
    archive = receipt['archive']
    require(Path(archive['path']).name == archive['path'], 'Unsafe final archive route')
    path = receipt_path.parent / archive['path']
    require(file_record(path) == {key: archive[key] for key in ('sha256', 'bytes')}, 'Final archive identity differs')
    return dict(archive=dict(path=path.relative_to(args.output).as_posix(), **file_record(path)),
                original_delivery_receipt=dict(path=receipt_path.relative_to(args.output).as_posix(),
                                               **file_record(receipt_path)))


def orchestrate(args):
    source = attest(args)
    for root in (TOOLS, args.product_repo, args.build, args.base, args.previous, args.official):
        require(not args.output.is_relative_to(root), 'Output must be outside every source/input tree')
    require(not args.output.exists() and not args.output.is_symlink(), 'A new output directory is required')
    initial = inputs(args, source)
    args.output.mkdir(parents=True)
    (args.output / 'standard').mkdir()
    (args.output / 'tooling-phases').mkdir()
    sources = args.output / 'tooling-source'
    sources.mkdir()
    for relative in (DRIVER, CONTRACT, README):
        target = sources / Path(relative).name
        shutil.copyfile(TOOLS / relative, target)
        require(file_record(target) == source['tools']['files'][relative], 'Tooling evidence copy differs')
    write_new(args.output / 'tooling-inputs.json', initial)
    result = dict(schema=1, passed=False, source=source, phases=[],
                  product_source_revision=PRODUCT_REVISION, tooling_source_revision=args.tools_revision)
    try:
        for phase in PHASES:
            command = child_command(args, phase)
            log = args.output / (phase + '.log')
            print(phase, flush=True)
            with log.open('xb') as sink:
                status = subprocess.run(command, cwd=args.product_repo, stdout=sink, stderr=subprocess.STDOUT)
            path = args.output / 'tooling-phases' / (phase + '.json')
            item = dict(phase=phase, command=command, exit_code=status.returncode,
                        log=dict(path=log.name, **file_record(log)))
            if path.exists():
                item['receipt'] = dict(path=path.relative_to(args.output).as_posix(), **file_record(path))
            result['phases'].append(item)
            require(status.returncode == 0 and path.exists() and read(path).get('passed') is True,
                    'Phase failed; retained log: ' + str(log))
        require(attest(args) == source and inputs(args, source) == initial, 'Source or original evidence changed during delivery')
        result.update(delivery_binding(args), passed=True,
                      input_receipt=dict(path='tooling-inputs.json', **file_record(args.output / 'tooling-inputs.json')))
    except BaseException as error:
        result['error'] = str(error)
        raise
    finally:
        write_new(args.output / 'tooling-delivery.json', result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tools-revision', required=True)
    parser.add_argument('--driver-sha256', required=True)
    parser.add_argument('--product-repo', type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument('--phase', choices=('all', *PHASES), default='all', help=argparse.SUPPRESS)
    for name in FIELDS:
        parser.add_argument(name, type=lambda value: Path(value).resolve())
    args = parser.parse_args()
    try:
        (orchestrate if args.phase == 'all' else execute_phase)(args)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()
