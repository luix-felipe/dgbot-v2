"""Explicit physical gate: not a fixture alias and never starts guessed drivers."""

from launch import LaunchDescription
from launch.actions import OpaqueFunction

from dgbot_sensors.bench import reject_physical


def generate_launch_description():
    return LaunchDescription([OpaqueFunction(function=reject_physical)])
