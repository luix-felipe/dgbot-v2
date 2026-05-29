import math
import socket
import struct

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan


HEADER_SIZE = 40
BLOCK_SIZE = 8
POINTS_PER_PACKET = 150
MAGIC = 0xFEF0010F


class OleiLr1bs5hDriver(Node):
    def __init__(self):
        super().__init__('olei_lr_1bs5h_driver')

        self.declare_parameter('udp_ip', '0.0.0.0')
        self.declare_parameter('udp_port', 2368)
        self.declare_parameter('output_topic', '/scan')
        self.declare_parameter('frame_id', 'laser_frame')
        self.declare_parameter('raw_fov_min_deg', 45.0)
        self.declare_parameter('raw_fov_max_deg', 315.0)
        self.declare_parameter('ros_angle_min_deg', -135.0)
        self.declare_parameter('ros_angle_max_deg', 135.0)
        self.declare_parameter('angle_increment_deg', 0.225)
        self.declare_parameter('range_min_m', 0.2)
        self.declare_parameter('range_max_m', 25.0)
        self.declare_parameter('expected_packet_size', 1240)
        self.declare_parameter('publish_invalid_as_inf', True)

        self.udp_ip = self.get_parameter('udp_ip').value
        self.udp_port = self.get_parameter('udp_port').value
        self.output_topic = self.get_parameter('output_topic').value
        self.frame_id = self.get_parameter('frame_id').value
        self.raw_fov_min_deg = self.get_parameter('raw_fov_min_deg').value
        self.raw_fov_max_deg = self.get_parameter('raw_fov_max_deg').value
        self.ros_angle_min_deg = self.get_parameter('ros_angle_min_deg').value
        self.ros_angle_max_deg = self.get_parameter('ros_angle_max_deg').value
        self.angle_increment_deg = self.get_parameter('angle_increment_deg').value
        self.range_min_m = self.get_parameter('range_min_m').value
        self.range_max_m = self.get_parameter('range_max_m').value
        self.expected_packet_size = self.get_parameter('expected_packet_size').value
        self.publish_invalid_as_inf = self.get_parameter('publish_invalid_as_inf').value

        self.sample_count = int(round(
            (self.ros_angle_max_deg - self.ros_angle_min_deg)
            / self.angle_increment_deg
        )) + 1

        self.publisher = self.create_publisher(LaserScan, self.output_topic, 10)

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((self.udp_ip, self.udp_port))
        self.sock.setblocking(False)

        self.previous_angle = None
        self.first_wrap_seen = False
        self.points_current_scan = []
        self.last_header = None
        self.first_packet_logged = False

        self.timer = self.create_timer(0.001, self.read_packets)

        self.get_logger().info(
            f'Listening for OLEI LR-1BS5H UDP packets on '
            f'{self.udp_ip}:{self.udp_port}; publishing {self.output_topic}'
        )

    def parse_header(self, data):
        magic, = struct.unpack_from('<I', data, 0)

        if magic != MAGIC:
            return None

        protocol_version, = struct.unpack_from('<H', data, 4)
        distance_ratio = data[6]
        model_raw = data[10:22]
        model = model_raw.split(b'\0', 1)[0].decode(errors='ignore')
        timestamp_ms, = struct.unpack_from('<I', data, 28)
        motor_info, = struct.unpack_from('<H', data, 32)
        rotation_rate = motor_info & 0x7FFF
        rotation_direction = (motor_info >> 15) & 0x01

        return {
            'protocol_version': protocol_version,
            'distance_ratio': distance_ratio,
            'model': model,
            'timestamp_ms': timestamp_ms,
            'rotation_rate': rotation_rate,
            'rotation_direction': rotation_direction,
        }

    def parse_point(self, block, distance_ratio):
        angle_raw, distance_raw, intensity_raw, _reserved = struct.unpack('<HHHH', block)

        if angle_raw >= 0xFF00:
            return None

        return {
            'angle_deg': angle_raw * 0.01,
            'distance_m': distance_raw * distance_ratio * 0.001,
            'intensity': intensity_raw,
            'distance_raw': distance_raw,
        }

    def parse_packet(self, data):
        header = self.parse_header(data)

        if header is None:
            return None, []

        points = []
        points_data = data[HEADER_SIZE:]

        for index in range(POINTS_PER_PACKET):
            start = index * BLOCK_SIZE
            end = start + BLOCK_SIZE
            block = points_data[start:end]
            point = self.parse_point(block, header['distance_ratio'])

            if point is not None:
                points.append(point)

        return header, points

    @staticmethod
    def raw_angle_to_ros_angle(raw_angle_deg):
        return raw_angle_deg - 180.0

    def build_laserscan(self, raw_points):
        ranges = [math.inf] * self.sample_count
        intensities = [0.0] * self.sample_count

        for point in raw_points:
            raw_angle = point['angle_deg']

            if raw_angle < self.raw_fov_min_deg or raw_angle > self.raw_fov_max_deg:
                continue

            ros_angle = self.raw_angle_to_ros_angle(raw_angle)
            index = int(round(
                (ros_angle - self.ros_angle_min_deg) / self.angle_increment_deg
            ))

            if index < 0 or index >= self.sample_count:
                continue

            distance = point['distance_m']

            if distance < self.range_min_m or distance > self.range_max_m:
                ranges[index] = math.inf if self.publish_invalid_as_inf else 0.0
                intensities[index] = 0.0
                continue

            ranges[index] = distance
            intensities[index] = float(point['intensity'])

        scan = LaserScan()
        scan.header.stamp = self.get_clock().now().to_msg()
        scan.header.frame_id = self.frame_id
        scan.angle_min = math.radians(self.ros_angle_min_deg)
        scan.angle_max = math.radians(self.ros_angle_max_deg)
        scan.angle_increment = math.radians(self.angle_increment_deg)

        scan_time = 0.1
        if self.last_header and self.last_header['rotation_rate'] > 0:
            scan_time = 60.0 / float(self.last_header['rotation_rate'])

        scan.scan_time = scan_time
        scan.time_increment = scan_time / max(1, self.sample_count - 1)
        scan.range_min = self.range_min_m
        scan.range_max = self.range_max_m
        scan.ranges = ranges
        scan.intensities = intensities

        return scan

    def read_packets(self):
        while True:
            try:
                data, _address = self.sock.recvfrom(2048)
            except BlockingIOError:
                return

            if len(data) != self.expected_packet_size:
                continue

            header, packet_points = self.parse_packet(data)

            if header is None:
                continue

            if not self.first_packet_logged:
                self.get_logger().info(
                    f"First valid packet: model={header['model']}, "
                    f"protocol=0x{header['protocol_version']:04X}, "
                    f"distance_ratio={header['distance_ratio']} mm/count, "
                    f"rotation_rate={header['rotation_rate']}"
                )
                self.first_packet_logged = True

            self.last_header = header

            for point in packet_points:
                angle = point['angle_deg']

                if self.previous_angle is not None and angle < self.previous_angle - 180.0:
                    if self.first_wrap_seen:
                        scan = self.build_laserscan(self.points_current_scan)
                        self.publisher.publish(scan)
                        self.points_current_scan = []
                    else:
                        self.first_wrap_seen = True
                        self.points_current_scan = []

                if self.first_wrap_seen:
                    self.points_current_scan.append(point)

                self.previous_angle = angle


def main(args=None):
    rclpy.init(args=args)
    node = OleiLr1bs5hDriver()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
