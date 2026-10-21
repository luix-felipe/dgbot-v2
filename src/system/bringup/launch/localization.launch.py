"""Factory and local EKF; no global map authority."""
from dgbot_bringup.profiles import make_launch


def generate_launch_description():
    return make_launch('localization', 'sim')
