"""Observer-profile tests for state-estimation validation."""

from pathlib import Path

import yaml


PACKAGE_ROOT = Path(__file__).parents[1]
RVIZ_FILE = PACKAGE_ROOT / 'rviz' / 'localization.rviz'


def test_rviz_compares_raw_and_filtered_odometry():
    config = yaml.safe_load(RVIZ_FILE.read_text(encoding='utf-8'))
    manager = config['Visualization Manager']
    odometry = [
        display for display in manager['Displays']
        if display['Class'] == 'rviz_default_plugins/Odometry'
    ]
    topics = {display['Topic']['Value'] for display in odometry}

    assert manager['Global Options']['Fixed Frame'] == 'odom'
    assert topics == {'/odom/raw', '/odometry/filtered'}
    assert all(display['Enabled'] is True for display in odometry)
    assert all(display['Covariance']['Value'] is False for display in odometry)

    tf_display = next(
        display for display in manager['Displays']
        if display['Class'] == 'rviz_default_plugins/TF'
    )
    assert tf_display['Enabled'] is False
    assert tf_display['Show Names'] is False
