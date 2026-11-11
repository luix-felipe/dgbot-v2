"""Installer fixtures: no real apt, sudo, network, ROS, Windows or device access."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


REPO = Path(__file__).resolve().parents[1]
PAYLOAD = b'fixture apt-source package, never a real deb\n'
PIN = 'f31d84adf5054c7d60ded0e82c0f776a77ea33af53d08f40b9ad7c94cca55296'
LOGGER = r'''
import json
import os
from pathlib import Path
import subprocess
import sys

tool = Path(sys.argv[0]).name
args = sys.argv[1:]
root = Path(os.environ['INSTALL_FIXTURE'])
with (root/'commands.jsonl').open('a') as stream:
    stream.write(json.dumps(dict(tool=tool, args=args, ros_distro=os.environ.get('ROS_DISTRO'),
                                pip_require_venv=os.environ.get('PIP_REQUIRE_VIRTUALENV')))+'\n')
if os.environ.get('FAIL_TOOL') == tool:
    sys.exit(73)
if tool == 'sudo':
    if args == ['-v']:
        sys.exit(0)
    sys.exit(subprocess.run(args).returncode)
if tool == 'id':
    print(os.environ.get('FIXTURE_UID', '1000'))
elif tool == 'uname':
    print(os.environ.get('FIXTURE_KERNEL', '6.8.0-generic'))
elif tool == 'dpkg':
    if args == ['--print-architecture']:
        print(os.environ.get('FIXTURE_ARCH', 'amd64'))
    elif args[:1] == ['-i']:
        (root/'apt-source-installed').touch()
elif tool == 'dpkg-query':
    if args == ['-W', r'-f=${binary:Package}\t${Version}\n']:
        print('fixture-package\t1.0')
    elif (root/'all-installed').exists() or (args[-1] == 'ros2-apt-source' and (root/'apt-source-installed').exists()):
        print('install ok installed', end='')
    else:
        sys.exit(1)
elif tool == 'curl':
    Path(args[args.index('--output')+1]).write_bytes(b'fixture apt-source package, never a real deb\n')
elif tool == 'apt-get':
    if 'install' in args and 'ros-jazzy-desktop' in args:
        (root/'all-installed').touch()
        (root/'jazzy.bash').write_text('export ROS_DISTRO=jazzy\n')
elif tool == 'rosdep':
    if args[0] == 'init':
        (root/'20-default.list').touch()
    if args[0] == 'check' and os.environ.get('MISSING_ROSDEP') == 'true':
        sys.exit(1)
'''


class Rig:
    def __init__(self, root):
        self.root = root
        (root/'scripts').mkdir()
        (root/'src').mkdir()
        (root/'src/example_package').mkdir()
        (root/'src/example_package/package.xml').write_text('<package format="3"><name>example_package</name></package>\n')
        (root/'bin').mkdir()
        shutil.copy2(REPO/'Makefile', root/'Makefile')
        source = (REPO/'scripts/install.sh').read_text()
        # Rewrite host paths only in the disposable copy, not via a production
        # bypass variable. Fixtures cannot redirect the actual system installer.
        source = source.replace('installer_os_file=/etc/os-release', f'installer_os_file="{root}/os-release"')
        source = source.replace('installer_ros_setup=/opt/ros/jazzy/setup.bash', f'installer_ros_setup="{root}/jazzy.bash"')
        source = source.replace('installer_rosdep_list=/etc/ros/rosdep/sources.list.d/20-default.list', f'installer_rosdep_list="{root}/20-default.list"')
        source = source.replace('/etc/apt/sources.list /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/*.sources', f'"{root}/legacy.list"')
        source = source.replace(PIN, hashlib.sha256(PAYLOAD).hexdigest())
        source = source.replace('/usr/bin/python3 -c', 'fixture-python -c')
        self.script = root/'scripts/install.sh'
        self.script.write_text(source)
        self.os_release()
        for tool in ('sudo', 'id', 'uname', 'dpkg', 'dpkg-query', 'curl', 'apt-get',
                     'add-apt-repository', 'rosdep', 'ros2', 'colcon', 'xacro', 'gz', 'fixture-python'):
            path = root/'bin'/tool
            path.write_text(f'#!{sys.executable}\n'+LOGGER)
            path.chmod(0o755)
        self.env = os.environ.copy()
        for key in ('VIRTUAL_ENV', 'CONDA_PREFIX', 'PYTHONHOME', 'ROS_DISTRO', 'WSL_DISTRO_NAME',
                    'WSL_INTEROP', 'DISPLAY', 'WAYLAND_DISPLAY', 'FAIL_TOOL', 'FIXTURE_KERNEL',
                    'FIXTURE_UID', 'FIXTURE_ARCH', 'MISSING_ROSDEP'):
            self.env.pop(key, None)
        self.env.update(INSTALL_FIXTURE=str(root), PATH=f'{root}/bin:{os.environ["PATH"]}')

    def os_release(self, system='ubuntu', version='24.04', codename='noble'):
        (self.root/'os-release').write_text(f'ID={system}\nVERSION_ID={version}\nVERSION_CODENAME={codename}\n')

    def ready(self):
        (self.root/'all-installed').touch()
        (self.root/'jazzy.bash').write_text('export ROS_DISTRO=jazzy\n')

    def run(self, *args, input='', **env):
        return subprocess.run(['bash', str(self.script), *args], env={**self.env, **env},
                              cwd=self.root, text=True, input=input, capture_output=True, timeout=20)

    def commands(self, tool=None):
        path = self.root/'commands.jsonl'
        rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
        return [row for row in rows if tool is None or row['tool'] == tool]

    def assert_no_install(self):
        assert not any(row['tool'] in ('sudo', 'apt-get', 'curl', 'dpkg', 'add-apt-repository')
                       and not (row['tool'] == 'dpkg' and row['args'] == ['--print-architecture'])
                       for row in self.commands())
        assert not (self.root/'artifacts').exists()


@pytest.fixture
def rig(tmp_path):
    root = tmp_path/'workspace with spaces'
    root.mkdir()
    return Rig(root)


def test_help_without_platform_or_commands(rig):
    (rig.root/'os-release').unlink()
    result = rig.run('--help')
    assert result.returncode == 0
    assert '--install' in result.stdout
    assert not rig.commands()


@pytest.mark.parametrize('args', [('--yes',), ('--check', '--yes'), ('--check', '--install'),
                                  ('--dry-run', '--install'), ('--real',), ('--install;false',)])
def test_bad_options_never_install(rig, args):
    assert rig.run(*args).returncode == 2
    rig.assert_no_install()


@pytest.mark.parametrize('system,version,codename', [('debian', '12', 'bookworm'),
    ('ubuntu', '22.04', 'jammy'), ('ubuntu', '26.04', 'resolute'), ('linuxmint', '22', 'noble')])
def test_unsupported_os_never_install(rig, system, version, codename):
    rig.os_release(system, version, codename)
    assert rig.run('--install', '--yes').returncode == 2
    rig.assert_no_install()


@pytest.mark.parametrize('settings', [dict(FIXTURE_ARCH='i386'), dict(FIXTURE_KERNEL='4.4.0-Microsoft'),
    dict(WSL_DISTRO_NAME='Ubuntu', FIXTURE_KERNEL='unknown'), dict(VIRTUAL_ENV='/tmp/venv'),
    dict(CONDA_PREFIX='/tmp/conda'), dict(PYTHONHOME='/usr'), dict(ROS_DISTRO='humble')])
def test_unsupported_environment_never_install(rig, settings):
    # PYTHONHOME can break the fake Python executables before the installer:
    # /usr is a valid fixture value, and the shell still refuses it explicitly.
    result = rig.run('--install', '--yes', **settings)
    assert result.returncode == 2, result.stderr
    rig.assert_no_install()


@pytest.mark.parametrize('arch,kernel,host', [('amd64', '6.8.0-generic', 'native'),
    ('arm64', '6.8.0-generic', 'native'), ('amd64', '6.6.87.2-microsoft-standard-WSL2', 'wsl2'),
    ('arm64', '6.6.87.2-microsoft-standard-WSL2', 'wsl2')])
def test_plan_is_read_only_and_host_neutral(rig, arch, kernel, host):
    result = rig.run('--dry-run', FIXTURE_ARCH=arch, FIXTURE_KERNEL=kernel)
    assert result.returncode == 0, result.stderr
    assert f'{arch} / {host}' in result.stdout
    assert 'SHA-256' in result.stdout
    assert 'ros-jazzy-ros-gz' in result.stdout
    assert not rig.commands('rosdep')
    rig.assert_no_install()


def test_default_check_reports_missing_without_install_or_cache_refresh(rig):
    result = rig.run()
    assert result.returncode == 1
    assert 'Ausente:' in result.stdout
    rig.assert_no_install()
    assert not rig.commands('rosdep')


def test_ready_check_only_checks_dependencies(rig):
    rig.ready()
    result = rig.run('--check')
    assert result.returncode == 0, result.stderr
    assert 'hardware NÃO foram validados' in result.stdout
    rig.assert_no_install()
    assert not rig.commands('rosdep')
    assert not rig.commands('ros2')


def test_missing_transitive_dependency_fails_check(rig):
    rig.ready()
    assert rig.run('--check', '--workspace', str(rig.root), MISSING_ROSDEP='true').returncode == 1
    rig.assert_no_install()


@pytest.mark.parametrize('answer', ['', 'não\n'])
def test_install_requires_confirmation_before_artifacts_or_sudo(rig, answer):
    assert rig.run('--install', input=answer).returncode == 2
    rig.assert_no_install()


def test_root_install_is_refused(rig):
    result = rig.run('--install', '--yes', FIXTURE_UID='0')
    assert result.returncode == 2
    assert 'usuário comum' in result.stderr
    rig.assert_no_install()


def test_legacy_ros_source_is_not_overwritten(rig):
    legacy = rig.root/'legacy.list'
    original = 'deb [arch=amd64] http://packages.ros.org/ros2/ubuntu noble main\n'
    legacy.write_text(original)
    result = rig.run('--install', '--yes')
    assert result.returncode == 2
    assert 'legada' in result.stderr
    assert legacy.read_text() == original
    rig.assert_no_install()


@pytest.mark.parametrize('prefix', ['#', '  #'])
def test_commented_legacy_source_does_not_block_install(rig, prefix):
    (rig.root/'legacy.list').write_text(f'{prefix} deb http://packages.ros.org/ros2/ubuntu noble main\n')
    result = rig.run('--install', '--yes')
    assert result.returncode == 0, result.stdout+result.stderr


@pytest.mark.parametrize('args,answer', [(('--install', '--yes'), ''), (('--install',), 'INSTALAR\n')])
def test_install_full_flow_and_no_robot_actions(rig, args, answer):
    result = rig.run(*args, '--workspace', str(rig.root), input=answer)
    assert result.returncode == 0, result.stdout+result.stderr
    commands = rig.commands()
    assert [row['args'][0] for row in rig.commands('rosdep')] == ['init', 'update', 'install', 'check']
    assert all(row['ros_distro'] == 'jazzy' for row in rig.commands('rosdep'))
    assert all(row['pip_require_venv'] == 'true' for row in rig.commands('rosdep'))
    install_args = next(row['args'] for row in rig.commands('rosdep') if row['args'][0] == 'install')
    assert install_args[install_args.index('--as-root')+1] == 'pip:false'
    assert [row['args'] for row in rig.commands('dpkg') if row['args'][0] == '-i']
    assert all('--no-remove' in row['args'] for row in rig.commands('apt-get') if 'install' in row['args'])
    assert any(row['args'] == ['--yes', '--no-update', 'universe'] for row in commands)
    assert not rig.commands('ros2')  # No CLI nodes/services/daemon, not even talker/listener.
    assert not rig.commands('colcon')
    assert not rig.commands('gz')
    runs = list((rig.root/'artifacts/ros2-install').glob('run.*'))
    assert len(runs) == 1
    assert (runs[0]/'exit-code.txt').read_text().strip() == '0'
    assert (runs[0]/'packages.tsv').read_text() == 'fixture-package\t1.0\n'
    assert 'ros=jazzy\ngazebo=harmonic' in (runs[0]/'platform.txt').read_text()


def test_repeat_reuses_managed_repo_and_rosdep_configuration(rig):
    for _ in range(2):
        result = rig.run('--install', '--yes')
        assert result.returncode == 0, result.stdout+result.stderr
    assert len(rig.commands('curl')) == 1
    assert len([row for row in rig.commands('rosdep') if row['args'] == ['init']]) == 1
    assert len(list((rig.root/'artifacts/ros2-install').glob('run.*'))) == 2


def test_checksum_mismatch_prevents_deb_execution(rig):
    source = rig.script.read_text().replace(hashlib.sha256(PAYLOAD).hexdigest(), '0'*64)
    rig.script.write_text(source)
    result = rig.run('--install', '--yes')
    assert result.returncode == 2
    assert 'SHA-256' in result.stdout+result.stderr
    assert not [row for row in rig.commands('dpkg') if row['args'][0] == '-i']
    assert not rig.commands('rosdep')


def test_final_dependency_check_failure_does_not_claim_install_success(rig):
    result = rig.run('--install', '--yes', '--workspace', str(rig.root), MISSING_ROSDEP='true')
    assert result.returncode == 1
    assert 'Preparação concluída' not in result.stdout
    run = next((rig.root/'artifacts/ros2-install').glob('run.*'))
    assert (run/'exit-code.txt').read_text().strip() == '1'
    assert not (run/'packages.tsv').exists()


@pytest.mark.parametrize('tool', ['sudo', 'apt-get', 'curl', 'dpkg', 'rosdep'])
def test_failures_preserve_exit_and_do_not_claim_success(rig, tool):
    if tool == 'dpkg':
        # Do not fail architecture discovery; fail only the privileged deb stage.
        fake = rig.root/'bin/dpkg'
        fake.write_text(fake.read_text().replace("os.environ.get('FAIL_TOOL') == tool:",
                                                "os.environ.get('FAIL_TOOL') == tool and args[:1] == ['-i']:"))
    result = rig.run('--install', '--yes', FAIL_TOOL=tool)
    assert result.returncode == 73, result.stdout+result.stderr
    assert 'Preparação concluída' not in result.stdout
    runs = list((rig.root/'artifacts/ros2-install').glob('run.*'))
    assert len(runs) == 1
    assert (runs[0]/'exit-code.txt').read_text().strip() == '73'


def test_workspace_lock_refuses_install_before_sudo(rig):
    import fcntl
    (rig.root/'artifacts').mkdir()
    with (rig.root/'artifacts/.workspace.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = rig.run('--install', '--yes', '--workspace', str(rig.root))
    assert result.returncode == 2
    assert not rig.commands('sudo')
    assert not (rig.root/'artifacts/ros2-install').exists()


def test_make_plan_does_not_install_and_yes_is_explicit(rig):
    result = subprocess.run(['/usr/bin/make', '-C', str(rig.root), 'install-plan'],
                            env=rig.env, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    rig.assert_no_install()
    result = subprocess.run(['/usr/bin/make', '-C', str(rig.root), 'install-deps', 'INSTALL_YES=true'],
                            env=rig.env, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stdout+result.stderr


def test_make_invalid_confirmation_is_not_shell_code(rig):
    marker = rig.root/'must-not-exist'
    result = subprocess.run(['/usr/bin/make', '-C', str(rig.root), 'install-deps',
                             f'INSTALL_YES=true; touch "{marker}"'], env=rig.env,
                            capture_output=True, text=True, timeout=20)
    assert result.returncode != 0
    assert not marker.exists()
    assert not rig.commands()
    rig.assert_no_install()


def test_make_parallel_read_only_targets_do_not_install(rig):
    rig.ready()
    result = subprocess.run(['/usr/bin/make', '-j8', '-C', str(rig.root),
                             'install-plan', 'install-check'], env=rig.env,
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stdout+result.stderr
    rig.assert_no_install()
    assert not rig.commands('ros2')


@pytest.mark.parametrize('mode', ['--dry-run', '--check', '--install'])
def test_copied_file_is_standalone_without_src_git_or_sibling_scripts(rig, mode):
    # Copy exactly one file outside scripts/; remove even the fixture project.
    standalone = rig.root/'portable folder'
    standalone.mkdir()
    shutil.copy2(rig.script, standalone/'install.sh')
    rig.script = standalone/'install.sh'
    (rig.root/'src/example_package/package.xml').unlink()
    (rig.root/'src/example_package').rmdir()
    (rig.root/'src').rmdir()
    if mode == '--check':
        rig.ready()
    args = [mode] + (['--yes'] if mode == '--install' else [])
    # A failing project check must have no effect when no project was requested.
    result = rig.run(*args, MISSING_ROSDEP='true')
    assert result.returncode == 0, result.stdout+result.stderr
    assert all(row['args'][0] in ('init', 'update') for row in rig.commands('rosdep'))
    assert not rig.commands('ros2')
    if mode != '--install':
        rig.assert_no_install()
    else:
        run = next((rig.root/'artifacts/ros2-install').glob('run.*'))
        assert 'workspace=none' in (run/'platform.txt').read_text()
        assert 'make doctor' not in result.stdout
        packages = next(row['args'] for row in rig.commands('apt-get') if 'ros-jazzy-desktop' in row['args'])
        assert set(('ros-dev-tools', 'ros-jazzy-ros2-control', 'ros-jazzy-ros2-controllers',
                    'ros-jazzy-navigation2', 'ros-jazzy-nav2-bringup', 'ros-jazzy-slam-toolbox',
                    'ros-jazzy-robot-localization')).issubset(packages)


def test_workspace_is_never_inferred_from_current_directory(rig):
    result = rig.run('--dry-run')
    assert result.returncode == 0
    assert 'Modo independente' in result.stdout
    assert 'Workspace opcional:' not in result.stdout
    rig.assert_no_install()


def test_arbitrary_workspace_is_resolved_even_with_spaces(rig):
    workspace = rig.root/'unrelated project'
    (workspace/'src/nested/pkg').mkdir(parents=True)
    (workspace/'src/nested/pkg/package.xml').write_text('<package/>')
    result = rig.run('--install', '--yes', '--workspace', str(workspace))
    assert result.returncode == 0, result.stdout+result.stderr
    actions = [row for row in rig.commands('rosdep') if row['args'][0] in ('install', 'check')]
    assert len(actions) == 2
    for row in actions:
        assert row['args'][row['args'].index('--from-paths')+1] == str(workspace/'src')
    assert (workspace/'artifacts/.workspace.lock').exists()


@pytest.mark.parametrize('args', [('--workspace',), ('--workspace', ''), ('--workspace', '--yes'),
    ('--log-dir',), ('--log-dir', ''), ('--workspace', '.', '--workspace', '.'),
    ('--log-dir', '.', '--log-dir', '.')])
def test_invalid_directory_arguments_never_install(rig, args):
    assert rig.run('--install', '--yes', *args).returncode == 2
    rig.assert_no_install()


@pytest.mark.parametrize('kind', ['missing', 'no-src', 'empty-src'])
def test_bad_workspace_fails_before_any_mutation(rig, kind):
    workspace = rig.root/'bad-workspace'
    if kind != 'missing':
        workspace.mkdir()
    if kind == 'empty-src':
        (workspace/'src').mkdir()
    assert rig.run('--install', '--yes', '--workspace', str(workspace)).returncode == 2
    rig.assert_no_install()


def test_custom_log_directory_and_shared_lock(rig):
    import fcntl
    logs = rig.root/'custom logs'
    result = rig.run('--install', '--yes', '--log-dir', str(logs))
    assert result.returncode == 0, result.stdout+result.stderr
    assert not (rig.root/'artifacts').exists()
    assert len(list(logs.glob('run.*'))) == 1
    sudo_count = len(rig.commands('sudo'))
    with (logs/'.install.lock').open('r+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = rig.run('--install', '--yes', '--log-dir', str(logs))
    assert result.returncode == 2
    assert len(rig.commands('sudo')) == sudo_count
    assert len(list(logs.glob('run.*'))) == 1


def test_production_pins_official_bootstrap_and_uses_system_python():
    source = (REPO/'scripts/install.sh').read_text()
    assert PIN in source
    assert 'installer_source_version=1.3.0' in source
    assert 'https://github.com/ros-infrastructure/ros-apt-source/releases/download/' in source
    assert '/usr/bin/python3 -c' in source
    assert '--proto-redir' in source
    assert 'sha256sum --check --status' in source
    assert '--break-system-packages' not in source
