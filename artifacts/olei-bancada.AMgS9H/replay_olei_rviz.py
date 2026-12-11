"""Mostra um PCAP de bancada no terminal e no RViz (arquivo ou fluxo de stdin)."""

import argparse
from dataclasses import dataclass
from itertools import cycle
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
TOPIC = '/olei/bancada/points'
LASER_SCAN_TOPIC = '/olei/bancada/scan'
FIXED_FRAME = 'olei_bancada'
SCAN_FRAME = 'olei_bancada_scan'
ANGLE_MIN = math.radians(-135)
ANGLE_MAX = math.radians(135)
ANGLE_STEP = math.radians(0.225)
RAY_COUNT = 1201
FULL_TURN_RAY_COUNT = 1600


@dataclass(frozen=True)
class ScanSample:
    first_ray_rx_ns: int
    scan_time: float
    ranges_m: tuple

    @property
    def time_increment(self):
        return self.scan_time / FULL_TURN_RAY_COUNT


def make_scan_sample(first_ray_rx_ns, period_ns, angles, distances):
    # Margem para jitter da captura em torno dos modos documentados de 10 a 25 Hz.
    if first_ray_rx_ns <= 0 or not 30_000_000 <= period_ns <= 130_000_000:
        return None
    if len(angles) != RAY_COUNT or len(distances) != RAY_COUNT:
        return None
    # O fio alterna 0,22°/0,23°. Só aceitamos a grade nominal se cada amostra
    # corresponder à sua posição, a no máximo 0,005° (quantização do protocolo).
    if any(abs(2 * (angle - 4500) - 45 * i) > 1 for i, angle in enumerate(angles)):
        return None
    return ScanSample(
        first_ray_rx_ns, period_ns / 1e9,
        tuple(mm / 1000 if mm is not None else math.nan for mm in distances),
    )


def pack_xyz(angles, distances):
    """Usa o ângulo medido de cada raio, sem reamostrar a varredura."""
    data = bytearray()
    for angle, mm in zip(angles, distances, strict=True):
        if mm is not None:
            radians = math.radians((angle - 18000) / 100)
            r = mm / 1000
            data.extend(struct.pack('<fff', math.cos(radians) * r, math.sin(radians) * r, 0))
    return bytes(data)


def terminal_plot(angles, distances, turn, streaming=False):
    valid = [mm for mm in distances if mm is not None]
    source = 'FLUXO PCAP' if streaming else 'PCAP GRAVADO'
    number = str(turn) if streaming else f'{turn}/3'
    limits = (f'Menor: {min(valid)/1000:.3f} m | maior: {max(valid)/1000:.3f} m'
              if valid else 'Nenhum retorno na faixa exibida (0,2 a 25 m).')
    lines = [
        f'OLEI | {source} | volta {number} | {len(valid)}/{len(angles)} retornos exibidos',
        limits,
        'Ângulo relativo | distância | cada # representa aprox. 0,25 m',
    ]
    for deg in range(-135, 136, 15):
        index = min(range(len(angles)), key=lambda i: abs(angles[i] - (18000 + deg * 100)))
        value = distances[index]
        angle = (angles[index] - 18000) / 100
        if value is None:
            lines.append(f'{angle:+7.2f}°  ---')
        else:
            bar = '#' * max(1, round(value / 250))
            lines.append(f'{angle:+7.2f}°  {value/1000:5.3f} m  {bar}')
    lines.append('--- = sem retorno exibido nesse raio; não indica espaço livre.')
    return '\n'.join(lines)


def show_in_rviz(args, frames):
    # O banco não usa /scan ou frames do robô. Limita a descoberta à própria máquina.
    os.environ.pop('ROS_LOCALHOST_ONLY', None)
    os.environ['ROS_DOMAIN_ID'] = '195' if args.scan else ('194' if args.fluxo_pcap else '193')
    os.environ['ROS_AUTOMATIC_DISCOVERY_RANGE'] = 'LOCALHOST'
    os.environ['ROS_STATIC_PEERS'] = ''
    os.environ['RMW_IMPLEMENTATION'] = 'rmw_fastrtps_cpp'

    import rclpy
    from geometry_msgs.msg import TransformStamped
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import LaserScan, PointCloud2, PointField
    from tf2_ros.static_transform_broadcaster import StaticTransformBroadcaster

    rclpy.init()
    try:
        node_name = 'olei_bancada_fluxo' if args.fluxo_pcap else 'olei_bancada_replay'
        node = rclpy.create_node('olei_bancada_scan' if args.scan else node_name)
        try:
            if args.scan:
                pub = node.create_publisher(LaserScan, LASER_SCAN_TOPIC, qos_profile_sensor_data)
            else:
                pub = node.create_publisher(PointCloud2, TOPIC, qos_profile_sensor_data)
            broadcaster = StaticTransformBroadcaster(node)
            transform = TransformStamped()
            transform.header.frame_id = FIXED_FRAME
            transform.header.stamp = node.get_clock().now().to_msg()
            transform.child_frame_id = SCAN_FRAME
            transform.transform.rotation.w = 1.0
            broadcaster.sendTransform(transform)
            config = 'olei-bancada-scan.rviz' if args.scan else 'olei-bancada.rviz'
            rviz = subprocess.Popen(['rviz2', '-d', str(HERE / config)])
            try:
                for data, plot in frames:
                    if not rclpy.ok() or rviz.poll() is not None:
                        break
                    if isinstance(data, ScanSample):
                        msg = LaserScan(
                            angle_min=ANGLE_MIN, angle_max=ANGLE_MAX, angle_increment=ANGLE_STEP,
                            time_increment=data.time_increment, scan_time=data.scan_time,
                            range_min=0.2, range_max=25.0, ranges=data.ranges_m,
                        )
                        msg.header.frame_id = SCAN_FRAME
                        msg.header.stamp.sec, msg.header.stamp.nanosec = divmod(
                            data.first_ray_rx_ns, 1_000_000_000,
                        )
                        pub.publish(msg)
                    elif data is not None:
                        msg = PointCloud2(
                            height=1, width=len(data) // 12, point_step=12, row_step=len(data),
                            data=data, is_dense=True,
                            fields=[PointField(name=name, offset=4 * i,
                                               datatype=PointField.FLOAT32, count=1)
                                    for i, name in enumerate('xyz')],
                        )
                        msg.header.frame_id = SCAN_FRAME
                        msg.header.stamp = node.get_clock().now().to_msg()
                        pub.publish(msg)
                    if plot is not None:
                        print_plot(plot, args)
            finally:
                if rviz.poll() is None:
                    rviz.terminate()
                    try:
                        rviz.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        rviz.kill()
                        rviz.wait()
        finally:
            node.destroy_node()
    finally:
        rclpy.try_shutdown()


def print_plot(plot, args):
    if sys.stdout.isatty() and not args.uma_vez:
        print('\x1b[2J\x1b[H', end='')
    print(plot, flush=True)


def recorded_frames(frames, once):
    for entry in frames if once else cycle(frames):
        yield entry
        if not once:
            time.sleep(1)


def streaming_frames(scan=False):
    from olei_bench_stream import live_turns

    previous = time.monotonic()
    last_plot = float('-inf')
    count = 0
    stale = False
    mode = 'LaserScan | stamp: recepção PCAP do primeiro raio (estimado)' if scan else 'PointCloud2'
    yield None, f'OLEI | {mode} | aguardando uma volta completa em stdin...'
    for entry in live_turns(sys.stdin.fileno(), scan_timing=scan):
        now = time.monotonic()
        sample = None
        turn = entry
        if scan and entry is not None:
            stamp, period, turn = entry
            sample = make_scan_sample(stamp, period, *turn)
            if sample is None:
                turn = None
        if turn is None:
            if now - previous >= 1.0 and not stale:
                stale = True
                yield (None if scan else b''), f'OLEI | SEM VOLTA VÁLIDA há 1 s | {count} voltas recebidas'
            else:
                # Deixa o chamador detectar encerramento do RViz mesmo sem uma volta nova.
                yield None, None
            continue
        angles, distances = turn
        previous, stale = now, False
        count += 1
        plot = None
        if now - last_plot >= 0.25:
            plot = terminal_plot(angles, distances, count, streaming=True)
            if scan:
                plot += f'\nLaserScan: {len(sample.ranges_m)} raios | volta estimada: {sample.scan_time * 1000:.1f} ms'
            last_plot = now
        yield (sample if scan else pack_xyz(angles, distances)), plot
    print(f'Fluxo PCAP encerrado. Voltas completas: {count}.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--so-terminal', action='store_true', help='Não iniciar ROS ou RViz.')
    parser.add_argument('--uma-vez', action='store_true', help='Mostrar as voltas e sair; só terminal.')
    parser.add_argument('--volta', type=int, choices=(1, 2, 3), help='Fixar uma volta.')
    parser.add_argument('--fluxo-pcap', action='store_true', help='Ler PCAP contínuo de stdin, sem replay.')
    parser.add_argument('--scan', action='store_true', help='Testar LaserScan a partir do fluxo PCAP.')
    args = parser.parse_args()
    if args.uma_vez and not args.so_terminal:
        parser.error('--uma-vez requer --so-terminal.')
    if args.scan and not args.fluxo_pcap:
        parser.error('--scan requer --fluxo-pcap; o JSON do replay não contém timestamps.')
    if args.fluxo_pcap:
        if args.uma_vez or args.volta or sys.stdin.isatty():
            parser.error('--fluxo-pcap requer PCAP em stdin e não aceita --volta/--uma-vez.')
        frames = streaming_frames(args.scan)
    else:
        capture = json.loads((HERE / 'olei-voltas.json').read_text(encoding='utf-8'))
        angles, turns = capture['angles'], capture['turns']
        indices = [args.volta - 1] if args.volta else range(len(turns))
        frames = recorded_frames([(pack_xyz(angles, turns[i]), terminal_plot(angles, turns[i], i + 1))
                                 for i in indices], args.uma_vez)
    try:
        if args.so_terminal:
            for _, plot in frames:
                if plot is not None:
                    print_plot(plot, args)
        else:
            show_in_rviz(args, frames)
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as error:
        parser.exit(1, f'OLEI: {error}\n')


if __name__ == '__main__':
    main()
