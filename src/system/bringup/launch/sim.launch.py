"""Factory, wheels and sensors with controller odometry authority."""
from dgbot_bringup.profiles import make_launch


def generate_launch_description():
    return make_launch('sim', 'sim')
