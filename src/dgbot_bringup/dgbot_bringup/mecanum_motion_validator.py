#!/usr/bin/env python3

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

        if not self.odom_received:
            x = message.pose.pose.position.x
            y = message.pose.pose.position.y

            self.get_logger().info(
                f'First odometry received: x={x: .3f}, y={y: .3f}'
            )

            self.odom_received = True


    def main (args=None):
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