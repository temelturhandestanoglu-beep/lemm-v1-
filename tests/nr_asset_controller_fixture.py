from pathlib import Path
from test_mochizuki_model_alias20 import function

def compose(root):
    fixture = (root/'tests/nr_asset_check_hf6.cpp.in').read_text()
    runtime = (root/'OptiScaler/framegen/nvngx/DanielRuntime.cpp').read_text()
    accept = function(runtime,'bool AcceptNrAssetResult(')
    controller = (root/'OptiScaler/dlssnr/backend/NrAssetCheck.h').read_text()
    # Supply only the bootstrap epoch and platform/asset boundaries. Execute the
    # complete production checker and the exact production acceptance CAS.
    return fixture.replace('// @ACCEPT@','struct Epoch { std::atomic<std::uint64_t> bootstrapEpoch{}; };\n'
                           'static Epoch& Get(){static Epoch e;return e;}\n'+accept).replace(
                           '// @CONTROLLER@',controller[controller.index('namespace DlssNr::Backend'):])
