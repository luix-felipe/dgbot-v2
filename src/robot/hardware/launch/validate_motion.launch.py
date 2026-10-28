"""Run automatic basic/combined motion regression on isolated mock or Gazebo.

Started in Sprint 5 and extended by later gates; never a physical commissioning
entry point. Validation publishes test intent through the logical safety chain.
"""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
import yaml
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.actions import IncludeLaunchDescription
from launch.actions import OpaqueFunction
from launch.actions import RegisterEventHandler
from launch.actions import Shutdown
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution

from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def _validator_exited(event, _context):
    """Preserve the validator result as the launch command result."""
    if event.returncode != 0:
        raise RuntimeError(
            f'Motion validation failed with exit code {event.returncode}'
        )
    return Shutdown(reason='Motion validation passed')


def _launch_validation(context):
    """Select exactly one backend after launch arguments are resolved."""
    backend = LaunchConfiguration('backend').perform(context)
    if backend not in ('mock', 'sim'):
        raise RuntimeError("backend must be either 'mock' or 'sim'")

    package_share = FindPackageShare('dgbot_hardware')
    controllers = yaml.safe_load((Path(get_package_share_directory('dgbot_hardware')) /
                                  'config/controllers.yaml').read_text())
    projection = controllers['mecanum_drive_controller']['ros__parameters']['kinematics'][
        'sum_of_robot_center_projection_on_X_Y_axis']
    safety_share = FindPackageShare('dgbot_safety')
    backend_launch = 'mock_control.launch.py'
    use_sim_time = False
    ground_truth_topic = ''

    if backend == 'sim':
        backend_launch = 'sim_control.launch.py'
        use_sim_time = True
        ground_truth_topic = '/ground_truth/odom'

    backend_profile = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([
                package_share,
                'launch',
                backend_launch,
            ])
        ),
        launch_arguments={
            'gui': LaunchConfiguration('gui'),
            'headless': LaunchConfiguration('headless'),
        }.items() if backend == 'sim' else {},
    )

    safety_profile = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(PathJoinSubstitution([
            safety_share,
            'launch',
            'safety.launch.py',
        ])),
        launch_arguments={
            'use_sim_time': 'true' if use_sim_time else 'false',
            'allow_test_source': 'true',
            'require_estop_heartbeat': 'false',
        }.items(),
    )

    actions = [backend_profile, safety_profile]
    if backend == 'sim':
        actions.append(Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            name='ground_truth_bridge',
            output='screen',
            parameters=[{'config_file': PathJoinSubstitution([
                package_share,
                'config',
                'motion_validation_bridge.yaml',
            ])}],
        ))

    validator = Node(
        package='dgbot_hardware',
        executable='motion_validator',
        name='motion_validator',
        output='screen',
        parameters=[
            PathJoinSubstitution([
                package_share,
                'config',
                'motion_validation.yaml',
            ]),
            {
                'run_validation': True,
                'backend': backend,
                'command_topic': 'cmd_vel/test',
                'ground_truth_topic': ground_truth_topic,
                'use_sim_time': use_sim_time,
                'include_diagonals': ParameterValue(
                    LaunchConfiguration('include_diagonals'), value_type=bool),
                'include_combined': ParameterValue(
                    LaunchConfiguration('include_combined'), value_type=bool),
                'kinematic_projection': projection,
            },
        ],
    )
    actions.append(validator)
    actions.append(RegisterEventHandler(OnProcessExit(
        target_action=validator,
        on_exit=_validator_exited,
    )))
    return actions


def generate_launch_description():
    """Declare the public validation arguments."""
    return LaunchDescription([
        DeclareLaunchArgument(
            'backend',
            default_value='mock',
            description="Validation backend: 'mock' or 'sim'.",
        ),
        DeclareLaunchArgument(
            'include_diagonals', default_value='false',
            description='Add two diagonal translations to the automatic gate.',
        ),
        DeclareLaunchArgument(
            'include_combined', default_value='false',
            description='Add constant body-twist arcs and their wheel-sign checks.',
        ),
        DeclareLaunchArgument(
            'gui',
            default_value='false',
            description='Open the Gazebo client for the sim profile.',
        ),
        DeclareLaunchArgument(
            'headless',
            default_value='true',
            description='Run Gazebo without rendering for the sim profile.',
        ),
        OpaqueFunction(function=_launch_validation),
    ])
