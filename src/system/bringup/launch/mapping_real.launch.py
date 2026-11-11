"""Physical mapping gate; no assumed map, driver or torque approval."""
from launch import LaunchDescription
from launch.actions import OpaqueFunction
from dgbot_navigation.offline import reject_physical_autonomy


def generate_launch_description():
    return LaunchDescription([OpaqueFunction(function=reject_physical_autonomy, kwargs={'mode': 'mapping'})])
