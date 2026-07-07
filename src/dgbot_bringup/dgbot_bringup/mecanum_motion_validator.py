#!/usr/bin/env python3

import math

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry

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
            self.publish_stop,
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

    def publish_stop(self):
        message = Twist()

        message.linear.x = 0.0
        message.linear.y = 0.0
        message.angular.z = 0.0

        self.cmd_pub.publish(message)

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
    
def main(args=None):
    rclpy.init(args=args)

    node = MecanumMotionValidator()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()