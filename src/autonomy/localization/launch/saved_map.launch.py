"""Load a saved occupancy grid in isolation, without SLAM or motion."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, RegisterEventHandler
from launch.events import matches_action
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import LifecycleNode
from launch_ros.event_handlers import OnStateTransition
from launch_ros.events.lifecycle import ChangeState
from launch_ros.parameter_descriptions import ParameterValue
from lifecycle_msgs.msg import Transition


def generate_launch_description():
    """Configure/activate through lifecycle transitions, not fixed sleeps."""
    server = LifecycleNode(
        package='nav2_map_server', executable='map_server', name='map_server',
        namespace='', output='screen',
        parameters=[{
            'yaml_filename': LaunchConfiguration('map'),
            'use_sim_time': ParameterValue(LaunchConfiguration('use_sim_time'), value_type=bool),
            'frame_id': 'map', 'topic_name': 'map',
        }],
    )
    activate = RegisterEventHandler(OnStateTransition(
        target_lifecycle_node=server, start_state='configuring', goal_state='inactive',
        entities=[EmitEvent(event=ChangeState(
            lifecycle_node_matcher=matches_action(server),
            transition_id=Transition.TRANSITION_ACTIVATE,
        ))],
    ))
    configure = EmitEvent(event=ChangeState(
        lifecycle_node_matcher=matches_action(server),
        transition_id=Transition.TRANSITION_CONFIGURE,
    ))
    return LaunchDescription([
        DeclareLaunchArgument('map', description='Absolute path to the saved map YAML.'),
        DeclareLaunchArgument('use_sim_time', default_value='false'),
        activate, server, configure,
    ])
