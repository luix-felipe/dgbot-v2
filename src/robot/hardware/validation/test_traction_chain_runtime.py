"""Safety -> official Mecanum -> plugin -> synthetic TCP -> measured test plant.

No physical endpoint, map, PLC program or physical release. Python is test
orchestration only; plugin, transport and fixture are C++.
"""

import os
from pathlib import Path
import re
import signal
import subprocess
import time
import xml.etree.ElementTree as ET

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus
import pytest
from std_srvs.srv import SetBool
import yaml

from test_mecanum_runtime import Rig, WHEELS


@pytest.fixture
def chain(tmp_path, request):
    path = Path(os.environ.get('DGBOT_VALIDATION_DIR', str(tmp_path)))/request.node.name
    rig = Rig(path)
    rig.report['backend'] = 'synthetic_tcp'
    rig.report['physical_release'] = False
    try:
        discovery_end = time.monotonic()+1.
        rig.probe.wait(lambda: time.monotonic() >= discovery_end, timeout=2.)
        assert rig.probe.get_node_names() == ['mecanum_regression_probe'], \
            'Refuse an occupied DDS domain before starting any test authority'
        assert Path(os.environ['DGBOT_TRACTION_FIXTURE']).is_file()
        rig.fixture = rig.start('fixture', [os.environ['DGBOT_TRACTION_FIXTURE']])
        rig.probe.wait(lambda: 'SYNTHETIC_FIXTURE_PORT=' in (path/'fixture.log').read_text(), timeout=5.)
        port = int(re.search(r'SYNTHETIC_FIXTURE_PORT=(\d+)', (path/'fixture.log').read_text())[1])
        policy = yaml.safe_load((rig.share/'config/traction_synthetic.yaml').read_text())
        assert policy['mode'] == 'synthetic_tcp' and policy['host'] == '127.0.0.1'
        policy['port'] = port
        policy_file = path/'synthetic.yaml'
        policy_file.write_text(yaml.safe_dump(policy))
        xml = subprocess.run(['xacro', str(rig.share/'urdf/dgbot_mock.urdf.xacro')],
                             check=True, capture_output=True, text=True, env=rig.env)
        robot = ET.fromstring(xml.stdout)
        hardware = robot.find('ros2_control/hardware')
        assert hardware.find('plugin').text == 'mock_components/GenericSystem'
        hardware.find('plugin').text = 'dgbot_hardware/DgbotSystem'
        ET.SubElement(hardware, 'param', name='policy_file').text = str(policy_file)
        # The fixture checks the complete vector in the plugin, not silent
        # per-joint controller-manager clipping. No production config changes.
        config = yaml.safe_load((rig.share/'config/controllers.yaml').read_text())
        cm = config['controller_manager']['ros__parameters']
        cm['enforce_command_limits'] = False
        cm['robot_description'] = ET.tostring(robot, encoding='unicode')
        manager_file = path/'controllers.yaml'
        manager_file.write_text(yaml.safe_dump(config))
        rig.start('manager', ['ros2', 'run', 'controller_manager', 'ros2_control_node',
                             '--ros-args', '--params-file', str(manager_file)])
        publisher_file = path/'publisher.yaml'
        publisher_file.write_text(yaml.safe_dump({'robot_state_publisher': {'ros__parameters': {
            'robot_description': cm['robot_description'], 'use_sim_time': False}}}))
        rig.start('description', ['ros2', 'run', 'robot_state_publisher', 'robot_state_publisher',
                                 '--ros-args', '--params-file', str(publisher_file)])
        for controller in ('joint_state_broadcaster', 'mecanum_drive_controller'):
            args = ['ros2', 'run', 'controller_manager', 'spawner', controller,
                    '--controller-manager-timeout', '25']
            if controller == 'mecanum_drive_controller':
                args += ['--controller-ros-args', '-r ~/reference:=/cmd_vel/safe '
                         '-r ~/odometry:=/odom/raw -r ~/tf_odometry:=/tf']
            rig.start(controller, args)
        rig.start('safety', ['ros2', 'run', 'dgbot_safety', 'command_safety',
                             '--ros-args', '-p', 'allow_test_source:=true'])
        rig.status = None
        rig.probe.create_subscription(DiagnosticArray, '/drive/status',
                                      lambda msg: setattr(rig, 'status', msg), 10)
        rig.probe.wait(lambda: rig.probe.matches([0.]*4) and rig.status is not None, timeout=30.)
        assert values(rig)['state'] == 'ready'
        assert values(rig)['physical_release'] == 'false'
        # No competing graph may be present in this isolated test domain.
        publishers = rig.probe.get_publishers_info_by_topic('/cmd_vel/safe')
        assert len(publishers) == 1 and publishers[0].node_name == 'command_safety'
        yield rig
    finally:
        rig.close()


def values(rig):
    return {item.key: item.value for item in rig.status.status[0].values}


def enable(rig, enabled, expected=True):
    client = rig.probe.create_client(SetBool, '/drive/set_enabled')
    assert client.wait_for_service(timeout_sec=3.)
    request = SetBool.Request()
    request.data = enabled
    future = client.call_async(request)
    rig.probe.wait(future.done, timeout=3., twist=(0., 0., 0.))
    response = future.result()
    rig.probe.destroy_client(client)
    assert response.success is expected, response.message


def test_safety_mecanum_tcp_feedback_odometry_and_disarm(chain):
    enable(chain, True)
    for command in ((.03, 0., 0.), (-.03, 0., 0.), (0., .03, 0.),
                    (0., 0., .08), (.03, .015, .04), (-.03, -.015, -.04)):
        expected = chain.inverse(command)
        assert max(abs(v) for v in expected) < 2.
        chain.probe.wait(lambda: chain.probe.matches(expected), timeout=5., twist=command)
        chain.probe.stream(.25, command)
        twist = chain.probe.odom.twist.twist
        assert [twist.linear.x, twist.linear.y, twist.angular.z] == pytest.approx(command, abs=.002)
        assert set(WHEELS) <= set(chain.probe.joints.name)
        chain.report['cases'].append({'command': command, 'measured': chain.probe.velocities()})
    # Missing source commands stop through the existing safety watchdog.
    chain.probe.wait(lambda: chain.probe.matches([0.]*4), timeout=1.)
    enable(chain, False)
    chain.probe.wait(lambda: values(chain)['state'] == 'ready', timeout=2.)
    chain.report['result'] = 'PASS'


@pytest.mark.parametrize('fault', ['frozen_feedback', 'whole_vector_limit'])
def test_chain_fault_latches_and_does_not_rearm(chain, fault):
    enable(chain, True)
    chain.probe.wait(lambda: chain.probe.matches(chain.inverse((.03, 0., 0.))),
                     timeout=5., twist=(.03, 0., 0.))
    if fault == 'frozen_feedback':
        os.kill(chain.fixture.pid, signal.SIGUSR1)
        command = (.03, 0., 0.)
    else:
        command = (.15, 0., 0.)
        assert max(abs(v) for v in chain.inverse(command)) > 2.
    chain.probe.wait(lambda: values(chain)['state'] == 'fault', timeout=3., twist=command)
    assert chain.status.status[0].level == DiagnosticStatus.ERROR
    enable(chain, True, expected=False)
    assert values(chain)['state'] == 'fault'
    chain.report.update(result='PASS', fault=fault)
