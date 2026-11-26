"""Pin the 1.03 core frame-scope API without changing historical release gates."""

import copy


BASELINE_EXPORTS = '3a7ba12f2f4fb24551ff6143eb1aba1ca06e2f9a8c5f1242e518ae7148db3a56'
PREPARE_EXPORTS = '7b303a769e884742f05217f8f0b885841f11b7bc4fdc40e6760bda2cecf3a117'


def bind(builder):
    builder.require(builder.VERSION == '1.03', 'Core export transition requires release 1.03')
    inherited_validate = builder.validate_binary
    inherited_replace = builder.legacy.replace_binaries

    def validate_binary(binary, report, revision, role, expected_sources, *, baseline_exports=None):
        if role == 'core':
            builder.require(baseline_exports == BASELINE_EXPORTS, 'Core baseline export contract differs')
            baseline_exports = PREPARE_EXPORTS
        # Keep the v231/v164 source, clean-build, byte, architecture and shader gates.
        return inherited_validate(binary, report, revision, role, expected_sources,
                                  baseline_exports=baseline_exports)

    def replace_binaries(tree, catalog, info, replacements, revision):
        builder.require(set(replacements) == set(builder.ROUTES), 'all six rebuilt binary roles are required')
        updated = copy.deepcopy(catalog)
        rows = [row for component in updated['components'] for row in component['files']
                if row['source'] == builder.ROUTES['core']]
        builder.require(len(rows) == 1 and rows[0]['exports_sha256'] == BASELINE_EXPORTS,
                        'Core baseline export contract differs')
        builder.require(replacements['core'][2]['exports_sha256'] == PREPARE_EXPORTS,
                        'Core frame-scope export contract differs')
        # Only the current in-memory catalog advances. The pinned historical tree
        # and every starting-byte/candidate-identity check remain unchanged.
        rows[0]['exports_sha256'] = PREPARE_EXPORTS
        inherited_replace(tree, updated, info, replacements, revision)
        catalog.clear()
        catalog.update(updated)

    # collect_builds resolves through the private legacy module; verify_package
    # resolves through the current builder. Both must enforce the same exact ABI.
    builder.legacy.validate_binary = builder.validate_binary = validate_binary
    builder.legacy.replace_binaries = replace_binaries
