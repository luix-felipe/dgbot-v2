"""Physical localization gate, not a fixture alias or a hardware launch."""
from launch import LaunchDescription
from launch.actions import OpaqueFunction
from dgbot_navigation.offline import reject_physical_autonomy


def generate_launch_description():
    return LaunchDescription([OpaqueFunction(function=reject_physical_autonomy, kwargs={'mode': 'localization'})])
