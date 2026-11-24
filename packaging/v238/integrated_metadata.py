"""Describe the one-KUR policy in the composed private edition."""

def bind(release):
    companion = release.companion
    original_asset = companion.asset_record
    original_info = companion.companion_info

    def asset_record():
        return dict(original_asset(), auto_install=True, import_required=False,
                    role='Default NVIDIA DLSSNR model for the game-local NeuralHub index',
                    install_condition='automatic_data_path_and_no_valid_existing_nr_record',
                    first_use_weight_extraction=True)

    def companion_info(standard_bytes):
        info = original_info(standard_bytes)
        integration = info['daniel_integration']
        setup = integration['setup_companion']
        standard_setup = release.builder.previous.daniel_setup.metadata()
        release.require(release.builder.same_json(setup, standard_setup),
                        'Unexpected standard NeuralHub setup contract')
        del setup['runtime_installed']
        setup.update(auto_install=True, install_condition='verified_host_and_manager_missing',
                     setup_argument='/S', manager_deployment_argument='--deploy-runtime',
                     native_setup_execution_verified=False)
        del integration['user_runtime_updated']
        integration['explicit_legacy_runtime_scope'] = 'v0.9.0-pre3_fg_only'
        integration['default_fg_model'] = dict(
            path='bundled/OptiScaler/streamline/nvngx_dlssg.dll', version='310.9.16.0',
            bytes=7506544, sha256='8d59d49b36410dd6b62fef2503a5871d347415bd85d943fa0848563a95dd50c7',
            install_condition='automatic_data_path_and_no_valid_existing_fg_record',
            physical_gpu_verified=False)
        integration['verified_runtime_reused'] = True
        integration['explicit_runtime_and_data_paths_preserved'] = True
        return info

    companion.asset_record = asset_record
    companion.companion_info = companion_info
