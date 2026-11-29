#!/usr/bin/env python3
"""Run the real Context submission, snapshot observation, safety and export against a controllable fence."""
from test_present_guide_safety import main

CASES = (
    'wait-delayed', 'wait-ready', 'wait-zero', 'wait-expired', 'wait-signal-failure',
    'wait-removed', 'wait-removed-during', 'wait-create-failure', 'wait-reset-failure',
    'wait-arm-failure', 'wait-failure', 'wait-stale-wake', 'wait-timeout',
    'wait-timeout-complete', 'wait-setup-expired', 'wait-setup-shortened',
    'wait-current-cut', 'wait-f5', 'wait-f5-cut', 'wait-reuse', 'wait-registration-pending',
    'wait-native-post', 'wait-scaled-post', 'wait-notification-pending',
    'wait-fractional-entry', 'wait-fractional-setup', 'wait-fractional-positive',
)

if __name__ == '__main__':
    raise SystemExit(main(CASES))
