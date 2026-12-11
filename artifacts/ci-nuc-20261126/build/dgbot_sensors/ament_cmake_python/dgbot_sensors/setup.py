from setuptools import find_packages
from setuptools import setup

setup(
    name='dgbot_sensors',
    version='0.0.0',
    packages=find_packages(
        include=('dgbot_sensors', 'dgbot_sensors.*')),
)
