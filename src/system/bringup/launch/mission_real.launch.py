"""Physical mission gate; never starts goals merely from a launch request."""
from launch import LaunchDescription
from launch.actions import OpaqueFunction
from dgbot_navigation.offline import reject_physical_autonomy


def generate_launch_description():
    return LaunchDescription([OpaqueFunction(function=reject_physical_autonomy, kwargs={'mode': 'mission'})])
