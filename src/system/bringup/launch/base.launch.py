"""Base controllers and sole safety authority, explicit mock or sim backend."""
from dgbot_bringup.profiles import make_launch


def generate_launch_description():
    return make_launch('base', 'mock')
