"""Pin the 2.3.8.1 NR prepare API without changing historical release gates."""

import copy


BASELINE_EXPORTS = 'ddf0fa03926d8bb339b0a1313deba31d38aa7a1a22ea4bac8ea93ce44b751269'
PREPARE_EXPORTS = '0ee28ec2cc98dfb92213fd81d5325d6af199d7920968b674c377975a216bffc2'


def bind(builder):
    builder.require(builder.VERSION == '2.3.8.1', 'NR export transition requires release 2.3.8.1')
    inherited_validate = builder.validate_binary
    inherited_replace = builder.legacy.replace_binaries

    def validate_binary(binary, report, revision, role, expected_sources, *, baseline_exports=None):
        if role == 'nr-runtime':
            builder.require(baseline_exports == BASELINE_EXPORTS, 'NR baseline export contract differs')
            baseline_exports = PREPARE_EXPORTS
        # Keep the v231/v164 source, clean-build, byte, architecture and shader gates.
        return inherited_validate(binary, report, revision, role, expected_sources,
                                  baseline_exports=baseline_exports)

    def replace_binaries(tree, catalog, info, replacements, revision):
        builder.require(set(replacements) == set(builder.ROUTES), 'all six rebuilt binary roles are required')
        updated = copy.deepcopy(catalog)
        rows = [row for component in updated['components'] for row in component['files']
                if row['source'] == builder.ROUTES['nr-runtime']]
        builder.require(len(rows) == 1 and rows[0]['exports_sha256'] == BASELINE_EXPORTS,
                        'NR baseline export contract differs')
        builder.require(replacements['nr-runtime'][2]['exports_sha256'] == PREPARE_EXPORTS,
                        'NR prepare export contract differs')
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
