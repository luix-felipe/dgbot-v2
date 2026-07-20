"""Contract tests for execution-profile boundaries in launch files."""

import ast
from pathlib import Path


PACKAGE_ROOT = Path(__file__).parents[1]
WORKSPACE_SRC = PACKAGE_ROOT.parent


def _launch_argument_defaults(path):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    defaults = {}

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not isinstance(node.func, ast.Name):
            continue
        if node.func.id != 'DeclareLaunchArgument' or not node.args:
            continue
        if not isinstance(node.args[0], ast.Constant):
            continue

        argument_name = node.args[0].value
        default = next(
            (keyword.value for keyword in node.keywords
             if keyword.arg == 'default_value'),
            None,
        )
        defaults[argument_name] = default

    return defaults


def test_generic_navigation_launch_requires_profile_inputs():
    launch_file = PACKAGE_ROOT / 'launch' / 'navigation.launch.py'

    defaults = _launch_argument_defaults(launch_file)

    assert defaults == {
        'use_sim_time': None,
        'params_file': None,
    }


def test_sim_bringup_selects_simulated_navigation_profile():
    launch_file = (
        WORKSPACE_SRC / 'dgbot_bringup' / 'launch' / 'sim.launch.py'
    )
    source = launch_file.read_text(encoding='utf-8')

    assert "'use_sim_time': 'true'" in source
    assert "'params_file': os.path.join(" in source
    assert "'sim'," in source
    assert "'nav2_params.yaml'" in source
