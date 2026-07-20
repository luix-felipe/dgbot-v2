#!/usr/bin/env python3

import math

from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node


class MecanumMotionValidator(Node):
    def __init__(self):
        super().__init__('mecanum_motion_validator')

        self.cmd_pub = self.create_publisher(
            Twist,
            '/cmd_vel',
            10,
        )

        self.command_timer = self.create_timer(
            0.1,
            self.timer_callback,
        )
        self.get_logger().info('Mecanum motion validator started')

        self.latest_odom = None
        self.odom_received = False
        self.current_x = None
        self.current_y = None
        self.current_yaw = None

        self.odom_sub = self.create_subscription(
            Odometry,
            '/odom',
            self.odom_callback,
            10,
        )

        self.linear_speed = self.declare_parameter('linear_speed', 0.15).value
        self.angular_speed = self.declare_parameter('angular_speed', 0.35).value
        self.motion_duration = self.declare_parameter(
            'motion_duration',
            2.0,
        ).value
        self.pause_duration = self.declare_parameter(
            'pause_duration',
            1.0,
        ).value

        self.get_logger().info(
            'Validator parameters: '
            f'linear_speed={self.linear_speed:.3f} m/s, '
            f'angular_speed={self.angular_speed:.3f} rad/s, '
            f'motion_duration={self.motion_duration:.3f} s, '
            f'pause_duration={self.pause_duration:.3f} s'
        )

        self.tests = [
            {
                'name': 'forward',
                'linear_x': self.linear_speed,
                'linear_y': 0.0,
                'angular_z': 0.0,
            },
            {
                'name': 'backward',
                'linear_x': -self.linear_speed,
                'linear_y': 0.0,
                'angular_z': 0.0,
            },
            {
                'name': 'left',
                'linear_x': 0.0,
                'linear_y': self.linear_speed,
                'angular_z': 0.0,
            },
            {
                'name': 'right',
                'linear_x': 0.0,
                'linear_y': -self.linear_speed,
                'angular_z': 0.0,
            },
            {
                'name': 'rotate_left',
                'linear_x': 0.0,
                'linear_y': 0.0,
                'angular_z': self.angular_speed,
            },
            {
                'name': 'rotate_right',
                'linear_x': 0.0,
                'linear_y': 0.0,
                'angular_z': -self.angular_speed,
            },
        ]

        self.current_test_index = 0
        self.state = 'waiting_odom'
        self.state_start_time = self.get_clock().now()
        self.start_x = None
        self.start_y = None
        self.start_yaw = None
        self.finished = False

    def publish_stop(self):
        message = Twist()

        message.linear.x = 0.0
        message.linear.y = 0.0
        message.angular.z = 0.0

        self.cmd_pub.publish(message)

    def timer_callback(self):
        if not self.odom_received:
            self.publish_stop()
            return

        if self.current_test_index >= len(self.tests):
            self.publish_stop()

            if not self.finished:
                self.get_logger().info('All mecanum validation tests finished')
                self.finished = True

            return

        if self.state == 'waiting_odom':
            self.start_current_test()
            return

        if self.state == 'moving':
            elapsed = self.elapsed_since_state_start()

            if elapsed < self.motion_duration:
                self.publish_test_command(self.tests[self.current_test_index])
                return

            self.finish_current_test()
            return

        if self.state == 'pausing':
            self.publish_stop()

            elapsed = self.elapsed_since_state_start()
            if elapsed >= self.pause_duration:
                self.current_test_index += 1
                self.state = 'waiting_odom'
                self.state_start_time = self.get_clock().now()

    def start_current_test(self):
        test = self.tests[self.current_test_index]
        test_name = test['name']

        self.start_x = self.current_x
        self.start_y = self.current_y
        self.start_yaw = self.current_yaw
        self.state = 'moving'
        self.state_start_time = self.get_clock().now()

        self.get_logger().info(
            f'Starting test {self.current_test_index + 1}/{len(self.tests)}: '
            f'{test_name}'
        )

    def finish_current_test(self):
        test = self.tests[self.current_test_index]
        test_name = test['name']
        self.publish_stop()

        delta_x = self.current_x - self.start_x
        delta_y = self.current_y - self.start_y
        delta_yaw = self.normalize_angle(self.current_yaw - self.start_yaw)

        expected_x = test['linear_x'] * self.motion_duration
        expected_y = test['linear_y'] * self.motion_duration
        expected_yaw = test['angular_z'] * self.motion_duration

        self.get_logger().info(
            f'Finished test {test_name!r}: '
            f'dx={delta_x:.3f} m, '
            f'dy={delta_y:.3f} m, '
            f'dyaw={delta_yaw:.3f} rad '
            f'({math.degrees(delta_yaw):.1f} deg)'
        )

        self.get_logger().info(
            'Expected vs measured: '
            f'{self.format_axis_result("x", delta_x, expected_x, "m")}; '
            f'{self.format_axis_result("y", delta_y, expected_y, "m")}; '
            f'{self.format_axis_result("yaw", delta_yaw, expected_yaw, "rad")}'
        )

        self.state = 'pausing'
        self.state_start_time = self.get_clock().now()

    def publish_test_command(self, test):
        message = Twist()

        message.linear.x = test['linear_x']
        message.linear.y = test['linear_y']
        message.angular.z = test['angular_z']

        self.cmd_pub.publish(message)

    def elapsed_since_state_start(self):
        now = self.get_clock().now()
        elapsed = now - self.state_start_time

        return elapsed.nanoseconds / 1_000_000_000.0

    def format_axis_result(self, name, measured, expected, unit):
        if abs(expected) < 1e-9:
            return (
                f'{name}: expected=0.000 {unit},'
                f'measured={measured:+.3f} {unit}'
            )

        signed_error = measured - expected
        magnitude_error = abs(measured) - abs(expected)
        magnitude_error_percent = magnitude_error / abs(expected) * 100.0

        return (
            f'{name}: expected={expected:+.3f} {unit}, '
            f'measured={measured:+.3f} {unit}, '
            f'signed_error={signed_error:+.3f} {unit}, '
            f'magnitude_error={magnitude_error_percent:+.1f}%'
        )

    def odom_callback(self, message):
        self.latest_odom = message

        self.current_x = message.pose.pose.position.x
        self.current_y = message.pose.pose.position.y

        orientation = message.pose.pose.orientation
        self.current_yaw = self.quaternion_to_yaw(orientation)

        if not self.odom_received:
            yaw_degrees = math.degrees(self.current_yaw)

            self.get_logger().info(
                'First odometry received: '
                f'x={self.current_x:.3f}, '
                f'y={self.current_y:.3f}, '
                f'yaw={self.current_yaw:.3f} rad '
                f'({yaw_degrees:.1f} deg)'
            )

        self.odom_received = True

    def quaternion_to_yaw(self, orientation):
        sin_yaw = 2.0 * (
            orientation.w * orientation.z + orientation.x * orientation.y
        )

        cos_yaw = 1.0 - 2.0 * (
            orientation.y ** 2 + orientation.z ** 2
        )

        return math.atan2(sin_yaw, cos_yaw)

    def normalize_angle(self, angle):
        while angle > math.pi:
            angle -= 2.0 * math.pi

        while angle < -math.pi:
            angle += 2.0 * math.pi

        return angle


def main(args=None):
    rclpy.init(args=args)

    node = MecanumMotionValidator()

    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
