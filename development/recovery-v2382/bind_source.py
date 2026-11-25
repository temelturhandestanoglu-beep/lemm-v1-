"""Bind this pending CI capsule to one final clean 2.3.8.2 product commit."""
from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
import re
import tempfile

import yaml

import common


HERE = Path(__file__).resolve().parent
FRAGMENT_BYTES = 65536


def identity(data):
    return dict(bytes=len(data), sha256=common.sha(data))


def bind(repo, controls=HERE):
    repo, controls = Path(repo).resolve(), Path(controls).resolve()
    common.require(not controls.is_relative_to(repo), 'Control capsule must be outside the product repository')
    template = json.loads(common.regular_file(controls, 'source.template.json').read_text())
    pending = json.loads(common.regular_file(controls, 'source.json').read_text())
    common.require(pending.get('finalized') is False and not (controls / 'parts').exists() and
                   not (controls / 'parts').is_symlink(), 'Control capsule is already bound')
    common.require(template.get('schema') == 1 and template.get('finalized') is False and
                   template.get('product_version') == common.PRODUCT_VERSION and
                   template['base']['revision'] == common.BASE_REVISION and
                   template['previous_product']['revision'] == common.PREVIOUS_REVISION,
                   'Reviewed pending template is required')
    product = common.source_identity(repo)
    common.require(not product['history_shallow'], 'Binding requires the complete local product history')
    common.require(product['revision'] != common.PREVIOUS_REVISION and
                   product['tree'] != template['previous_product']['tree'],
                   'A new product commit with actual source changes is required')
    common.git(repo, 'merge-base', '--is-ancestor', common.BASE_REVISION, common.PREVIOUS_REVISION)
    common.git(repo, 'merge-base', '--is-ancestor', common.PREVIOUS_REVISION, product['revision'])
    for name in ('base', 'previous_product'):
        expected = template[name]
        actual_tree = common.git(repo, 'rev-parse', expected['revision'] + '^{tree}').decode('ascii').strip()
        common.require(actual_tree == expected['tree'], 'Pinned source tree differs: ' + name)

    header = common.regular_file(repo, 'OptiScaler/resource.h').read_text()
    for key, expected in [('VER_FORK_VERSION', common.PRODUCT_VERSION), ('VER_FORK_RELEASE_BUILD', 'final')]:
        values = re.findall(r'^\s*#define\s+' + key + r'\s+"([^"]+)"\s*$', header, re.MULTILINE)
        common.require(values == [expected], 'Product release header differs: ' + key)
    build = common.regular_file(repo, template['build_script']).read_bytes()
    workflow = common.regular_file(repo, template['cpu_workflow']).read_bytes()
    parsed = yaml.safe_load(workflow)
    steps = parsed.get('jobs', {}).get('test', {}).get('steps', []) if isinstance(parsed, dict) else []
    common.require(isinstance(steps, list), 'Current CPU workflow steps are invalid')
    run_steps = [step for step in steps if isinstance(step, dict) and 'run' in step]
    common.require(run_steps and all(isinstance(step['run'], str) and step['run'].strip() for step in run_steps),
                   'Current CPU workflow has no valid command groups')

    with tempfile.TemporaryDirectory(prefix='bind-', dir=controls) as temporary:
        work = Path(temporary)
        bundle = work / 'target-after-v238.bundle'
        common.git(repo, 'bundle', 'create', str(bundle), 'HEAD', '^' + common.BASE_REVISION)
        common.git(repo, 'bundle', 'verify', str(bundle))
        heads = common.git(repo, 'bundle', 'list-heads', str(bundle)).decode('ascii').splitlines()
        common.require(heads == [product['revision'] + ' HEAD'], 'Source delta advertises another revision')
        raw = bundle.read_bytes()
        common.require(0 < len(raw) <= 16 * 1024 * 1024, 'Source delta exceeds the reviewed bound')
        parts_dir = work / 'parts'
        parts_dir.mkdir()
        parts = []
        for index, offset in enumerate(range(0, len(raw), FRAGMENT_BYTES)):
            decoded = raw[offset:offset + FRAGMENT_BYTES]
            encoded = base64.b64encode(decoded)
            name = f'part-{index:03d}.b64'
            (parts_dir / name).write_bytes(encoded)
            parts.append(dict(path=name, encoded=identity(encoded), decoded=identity(decoded)))
        spec = dict(template, finalized=True, product=product,
                    build_script_sha256=common.sha(build), cpu_workflow_sha256=common.sha(workflow),
                    expected_cpu_groups=len(run_steps),
                    delta=dict(name=bundle.name, ref='HEAD', **identity(raw), parts=parts))
        common.validate_spec(spec)
        common.require(common.source_identity(repo) == product, 'Product changed while binding the capsule')
        # Publish the final specification last. An interrupted binding remains
        # unusable; the pipeline never accepts parts without a finalized spec.
        parts_dir.rename(controls / 'parts')
        common.write_json(controls / 'source.json', spec)
    return spec


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    args = parser.parse_args()
    spec = bind(args.repo)
    print(json.dumps(dict(product=spec['product'], expected_cpu_groups=spec['expected_cpu_groups'],
                          delta_bytes=spec['delta']['bytes'], finalized=True), sort_keys=True))


if __name__ == '__main__':
    main()
