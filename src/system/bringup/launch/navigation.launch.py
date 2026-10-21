"""Factory, EKF, AMCL and Nav2; mission motion is opt-in."""
from dgbot_bringup.profiles import make_launch


def generate_launch_description():
    return make_launch('navigation', 'sim')
