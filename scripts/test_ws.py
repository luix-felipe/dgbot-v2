"""Test the Makefile interface with fake tools, never ROS/DDS or hardware."""

import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest


REPOSITORY = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('policy,incoming,expected', [
    (None, None, '1'), ('software', '0', '1'), ('software', '1', '1'),
    ('native', '1', 'unset'), ('native', '0', 'unset'), ('native', None, 'unset'),
])
def test_ci_rendering_selection_is_explicit_and_preserves_driver(policy, incoming, expected):
    env = os.environ.copy()
    env.pop('DGBOT_CI_RENDERING', None)
    env.pop('LIBGL_ALWAYS_SOFTWARE', None)
    env['GALLIUM_DRIVER'] = 'fixture-driver'
    if policy is not None:
        env['DGBOT_CI_RENDERING'] = policy
    if incoming is not None:
        env['LIBGL_ALWAYS_SOFTWARE'] = incoming
    result = subprocess.run([
        'bash', '-c', 'source "$1" || exit $?; printf "%s|%s" "${LIBGL_ALWAYS_SOFTWARE-unset}" "$GALLIUM_DRIVER"',
        'bash', str(REPOSITORY/'scripts/ci_rendering.sh'),
    ], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout == expected+'|fixture-driver'


@pytest.mark.parametrize('policy', ['', 'true', 'auto', 'real'])
def test_invalid_ci_rendering_is_rejected(policy):
    result = subprocess.run([
        'bash', '-c', 'source "$1"', 'bash', str(REPOSITORY/'scripts/ci_rendering.sh'),
    ], env={**os.environ, 'DGBOT_CI_RENDERING': policy}, capture_output=True, text=True)
    assert result.returncode == 2
    assert 'software or native' in result.stderr


LOGGER = '''#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys

tool = Path(sys.argv[0]).name
entry = dict(tool=tool, args=sys.argv[1:],
             underlay=os.environ.get('DGBOT_TEST_UNDERLAY'),
             overlay=os.environ.get('DGBOT_TEST_OVERLAY'))
with open(os.environ['DGBOT_TEST_LOG'], 'a') as stream:
    stream.write(json.dumps(entry)+'\\n')
if tool == 'ros2' and sys.argv[1:3] == ['pkg', 'prefix']:
    print(os.environ['DGBOT_TEST_PREFIX'])
if tool == 'colcon' and sys.argv[1:2] == ['test']:
    sys.exit(int(os.environ.get('DGBOT_TEST_FAILURE', '0')))
if tool == 'colcon' and sys.argv[1:2] == ['test-result']:
    sys.exit(int(os.environ.get('DGBOT_RESULT_FAILURE', '0')))
if tool == 'ci' and sys.argv[1:2] == [os.environ.get('DGBOT_CI_FAILURE')]:
    sys.exit(7)
'''


class Rig:
    def __init__(self, path):
        self.path = path
        (path/'scripts').mkdir(parents=True)
        (path/'src').mkdir()
        for name in ('Makefile', 'scripts/ws.sh'):
            shutil.copy2(REPOSITORY/name, path/name)
        self.bin = path/'bin'
        self.bin.mkdir()
        for tool in ('ros2', 'colcon', 'xacro', 'ci'):
            executable = self.bin/tool
            executable.write_text(LOGGER)
            executable.chmod(0o755)
        (path/'scripts/ci.sh').write_text('#!/usr/bin/env bash\nexec ci "$@"\n')
        self.setup = path/'jazzy.bash'
        self.setup.write_text('export ROS_DISTRO=jazzy\nexport DGBOT_TEST_UNDERLAY=loaded\n')
        (path/'install').mkdir()
        (path/'install/setup.bash').write_text('export DGBOT_TEST_OVERLAY=loaded\n')
        self.prefix = path/'install/dgbot_bringup'
        launch = self.prefix/'share/dgbot_bringup/launch'
        launch.mkdir(parents=True)
        for name in ('description', 'base', 'sim', 'localization', 'slam', 'navigation', 'commissioning'):
            (launch/f'{name}.launch.py').touch()
        sensor_launch = self.prefix/'share/dgbot_sensors/launch'
        sensor_launch.mkdir(parents=True)
        for name in ('sensors_offline', 'replay_sensors'):
            (sensor_launch/f'{name}.launch.py').touch()
        autonomy_launch = self.prefix/'share/dgbot_navigation/launch'
        autonomy_launch.mkdir(parents=True)
        (autonomy_launch/'autonomy_offline.launch.py').touch()
        (path/'build/dgbot_description').mkdir(parents=True)
        (path/'build/dgbot_description/CTestTestfile.cmake').touch()
        self.log = path/'commands.jsonl'
        self.env = os.environ.copy()
        for key in ('DGBOT_TEST_FAILURE', 'DGBOT_RESULT_FAILURE', 'DGBOT_CI_FAILURE'):
            self.env.pop(key, None)
        self.env.update(PATH=f'{self.bin}:{os.environ["PATH"]}', ROS_SETUP=str(self.setup),
                        OVERLAY='install/setup.bash', PACKAGES='', BACKEND='', BUILD_TYPE='RelWithDebInfo',
                        GUI='true', HEADLESS='false', RVIZ='true', AUTO_ARM='true', PAYLOAD='0.0',
                        MAP='', PARAMS_FILE='', MISSION_FILE='', BAG='', ROS_DOMAIN_ID='191',
                        ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST', ROS_LOCALHOST_ONLY='', DGBOT_TEST_LOG=str(self.log),
                        DGBOT_TEST_PREFIX=str(self.prefix))

    def run(self, *args, success=True):
        result = subprocess.run(['make', '--no-print-directory', *args], cwd=self.path,
                                env=self.env, capture_output=True, text=True, timeout=10)
        if success:
            assert result.returncode == 0, result.stdout+result.stderr
        else:
            assert result.returncode != 0, result.stdout+result.stderr
        return result

    def calls(self, tool=None):
        entries = [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        return [entry for entry in entries if tool is None or entry['tool'] == tool]


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path/'workspace')


def test_default_help_and_dry_run_have_no_side_effects(rig):
    rig.env['ROS_SETUP'] = '/missing/ros/setup.bash'
    assert 'Uso: make' in rig.run().stdout
    rig.run('-n', 'mission')
    rig.run('-n', 'ci')
    assert rig.calls() == []
    assert not (rig.path/'artifacts').exists()


def test_doctor_and_list_need_no_overlay_and_do_not_launch(rig):
    rig.env['OVERLAY'] = 'missing.bash'
    assert 'Overlay ainda não compilado' in rig.run('doctor').stdout
    rig.run('list')
    assert rig.calls('colcon')[-1]['args'] == ['list', '--base-paths', str(rig.path/'src')]
    assert rig.calls('ros2') == []


def test_build_includes_dependencies_and_does_not_source_old_overlay(rig):
    rig.env['OVERLAY'] = 'missing.bash'
    rig.run('build', 'PACKAGES=dgbot_sensors dgbot_description', 'BUILD_TYPE=Debug')
    command = rig.calls('colcon')[-1]
    assert command['underlay'] == 'loaded' and command['overlay'] is None
    assert command['args'][0] == 'build'
    assert '--packages-up-to' in command['args']
    assert '-DCMAKE_BUILD_TYPE=Debug' in command['args']


@pytest.mark.parametrize('failure,result_failure', [(0, 0), (7, 0), (0, 5), (7, 5)])
def test_test_always_reports_results_and_preserves_failure(rig, failure, result_failure):
    rig.env.update(DGBOT_TEST_FAILURE=str(failure), DGBOT_RESULT_FAILURE=str(result_failure))
    rig.run('test', 'PACKAGES=dgbot_description', success=not (failure or result_failure))
    commands = rig.calls('colcon')
    assert [entry['args'][0] for entry in commands] == ['test', 'test-result']
    assert '--return-code-on-test-failure' in commands[0]['args']
    assert '--packages-select' in commands[0]['args']
    assert commands[0]['overlay'] == 'loaded'


def test_test_refuses_empty_build_and_missing_overlay(rig):
    (rig.path/'build/dgbot_description/CTestTestfile.cmake').unlink()
    assert 'Nenhum build de testes' in rig.run('test', success=False).stderr
    assert rig.calls() == []
    rig.env['OVERLAY'] = 'missing.bash'
    assert 'Overlay ausente' in rig.run('sim', success=False).stderr


@pytest.mark.parametrize('target,backend,launch', [
    ('description', 'mock', 'description'), ('base', 'mock', 'base'),
    ('sim', 'sim', 'sim'), ('localization', 'sim', 'localization'),
    ('slam', 'sim', 'slam'), ('navigation', 'sim', 'navigation'),
    ('mission', 'sim', 'navigation'),
])
def test_launch_uses_explicit_backend_and_only_mission_requests_motion(rig, target, backend, launch):
    rig.run(target)
    command = rig.calls('ros2')[-1]
    assert command['overlay'] == command['underlay'] == 'loaded'
    assert command['args'][:3] == ['launch', 'dgbot_bringup', f'{launch}.launch.py']
    assert f'backend:={backend}' in command['args']
    assert 'allow_test_source:=false' in command['args']
    assert ('run_mission:=true' in command['args']) is (target == 'mission')
    assert sum(arg.startswith('run_mission:=') for arg in command['args']) == 1


def test_base_sim_and_named_navigation_variables_are_passed_without_shell_eval(rig):
    rig.run('base', 'BACKEND=sim', 'HEADLESS=true', 'GUI=false', 'RVIZ=false', 'PAYLOAD=2.0')
    assert 'backend:=sim' in rig.calls('ros2')[-1]['args']
    value = str(rig.path/'map with spaces; touch UNEXPECTED.yaml')
    rig.run('navigation', f'MAP={value}', 'AUTO_ARM=false')
    command = rig.calls('ros2')[-1]['args']
    assert f'map:={value}' in command and 'auto_arm:=false' in command
    assert not (rig.path/'UNEXPECTED.yaml').exists()


@pytest.mark.parametrize('args', [
    ('real',), ('hybrid',), ('real-sensors',), ('base', 'BACKEND=real'),
    ('navigation', 'BACKEND=real'), ('sim', 'BACKEND=mock'),
    ('commissioning', 'BACKEND=real'), ('sim', 'GUI=maybe'),
])
def test_unsafe_or_incompatible_selection_is_rejected_before_ros(rig, args):
    rig.env['ROS_SETUP'] = '/missing/setup.bash'
    rig.run(*args, success=False)
    assert rig.calls() == []


def test_commissioning_cannot_forward_physical_transport(rig):
    rig.run('commissioning', 'TRANSPORT=physical_tcp', 'LAUNCH_ARGS=allow_physical_reads:=true')
    assert rig.calls('ros2')[-1]['args'] == ['launch', 'dgbot_bringup', 'commissioning.launch.py']


def test_sensor_offline_and_replay_never_forward_motion_arguments(rig):
    rig.run('sensors-offline', 'AUTO_ARM=true', 'LAUNCH_ARGS=source_mode:=physical')
    assert rig.calls('ros2')[-1]['args'] == ['launch', 'dgbot_sensors', 'sensors_offline.launch.py']
    path = str(rig.path/'bag with spaces; touch UNEXPECTED')
    rig.run('sensors-replay', f'BAG={path}')
    assert rig.calls('ros2')[-1]['args'] == ['launch', 'dgbot_sensors', 'replay_sensors.launch.py', f'bag:={path}']
    assert not (rig.path/'UNEXPECTED').exists()


def test_autonomy_offline_cannot_forward_motion_or_physical_arguments(rig):
    rig.run('autonomy-offline', 'AUTO_ARM=true', 'LAUNCH_ARGS=source_mode:=real run_mission:=true')
    assert rig.calls('ros2')[-1]['args'] == ['launch', 'dgbot_navigation', 'autonomy_offline.launch.py']


@pytest.mark.parametrize('target,values', [
    ('sensors-offline', {'ROS_DOMAIN_ID': ''}), ('sensors-offline', {'ROS_DOMAIN_ID': '0'}),
    ('sensors-offline', {'ROS_DOMAIN_ID': '233'}), ('sensors-offline', {'BACKEND': 'mock'}),
    ('sensors-offline', {'ROS_AUTOMATIC_DISCOVERY_RANGE': 'SUBNET'}),
    ('sensors-offline', {'ROS_LOCALHOST_ONLY': '1'}), ('sensors-replay', {'BAG': ''}),
    ('autonomy-offline', {'BACKEND': 'real'}), ('autonomy-offline', {'ROS_DOMAIN_ID': '0'}),
])
def test_sensor_preconditions_fail_before_loading_ros(rig, target, values):
    rig.env.update(values)
    rig.env['ROS_SETUP'] = '/missing/setup.bash'
    rig.run(target, success=False)
    assert rig.calls() == []


@pytest.mark.parametrize('args', [('build', 'PACKAGES=--bad'), ('build', 'BUILD_TYPE=invalid')])
def test_invalid_build_arguments_do_not_call_colcon(rig, args):
    rig.run(*args, success=False)
    assert rig.calls() == []


def test_missing_or_non_jazzy_setup_and_missing_launch_fail_early(rig):
    rig.env['ROS_SETUP'] = '/missing/setup.bash'
    assert 'Ambiente ROS ausente' in rig.run('build', success=False).stderr
    rig.env['ROS_SETUP'] = str(rig.setup)
    rig.setup.write_text('export ROS_DISTRO=humble\n')
    assert 'Jazzy' in rig.run('build', success=False).stderr
    assert rig.calls() == []
    rig.setup.write_text('export ROS_DISTRO=jazzy\n')
    (rig.prefix/'share/dgbot_bringup/launch/sim.launch.py').unlink()
    assert 'Launch ausente' in rig.run('sim', success=False).stderr
    assert all(entry['args'][0] != 'launch' for entry in rig.calls('ros2'))


def test_health_and_shutdown_use_only_documented_services(rig):
    rig.run('health'); rig.run('shutdown'); rig.run('status')
    calls = [entry['args'] for entry in rig.calls('ros2')]
    assert calls == [
        ['service', 'call', '/system/health', 'std_srvs/srv/Trigger', '{}'],
        ['service', 'call', '/system/shutdown', 'std_srvs/srv/Trigger', '{}'],
        ['node', 'list'], ['topic', 'list', '-t'],
    ]


def test_ci_reuses_existing_script_in_order_and_stops_on_failure(rig):
    rig.env['ROS_SETUP'] = '/missing/setup.bash'
    rig.run('ci')
    assert [entry['args'] for entry in rig.calls('ci')] == [['build'], ['static'], ['mock']]
    rig.log.unlink()
    rig.env['DGBOT_CI_FAILURE'] = 'static'
    rig.run('ci', success=False)
    assert [entry['args'] for entry in rig.calls('ci')] == [['build'], ['static']]


@pytest.mark.parametrize('gate', ['build', 'static', 'mock', 'motion-sim', 'simulation'])
def test_individual_ci_targets_forward_exact_gate(rig, gate):
    rig.run(f'ci-{gate}')
    assert rig.calls('ci')[-1]['args'] == [gate]


def test_make_parallel_flag_keeps_ci_and_local_targets_sequential(rig):
    rig.run('-j4', 'ci-build', 'ci-static', 'ci-mock')
    assert [entry['args'] for entry in rig.calls('ci')] == [['build'], ['static'], ['mock']]


def test_another_local_build_lock_is_rejected(rig):
    import fcntl
    (rig.path/'artifacts').mkdir()
    with (rig.path/'artifacts/.workspace.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert 'já em execução' in rig.run('build', success=False).stderr
    assert rig.calls() == []
