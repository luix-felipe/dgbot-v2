from glob import glob

from setuptools import find_packages, setup

package_name = 'dgbot_sensors'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/config/sim', glob('config/sim/*.yaml')),
        ('share/' + package_name + '/config/real', glob('config/real/*.yaml')),
        ('share/' + package_name + '/config/hybrid', glob('config/hybrid/*.yaml')),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='dgbot',
    maintainer_email='luix.felipe008@gmail.com',
    description='Sensor drivers and launch files for the DGBOT AMR',
    license='TODO: License declaration',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'olei_lr_1bs5h_driver = dgbot_sensors.olei_lr_1bs5h_driver:main',
        ],
    },
)
