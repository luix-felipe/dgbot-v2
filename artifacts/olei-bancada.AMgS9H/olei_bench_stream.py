"""Converte PCAP Ethernet de stdin em voltas do OLEI, sem interface de rede."""

import ctypes as c
import os
from pathlib import Path
import select
import struct
import time


def ethernet_frames(fd, *, timestamps=False):
    # PCAP clássico: cabeçalho global de 24 bytes, depois registros de 16 bytes.
    endian = None
    buffer = bytearray()
    while True:
        if not select.select([fd], [], [], 0.25)[0]:
            yield None
            continue
        chunk = os.read(fd, 16384)
        if not chunk:
            if buffer:
                raise ValueError('PCAP interrompido no meio de um cabeçalho/quadro.')
            return
        buffer.extend(chunk)
        if endian is None:
            if len(buffer) < 24:
                continue
            magic = bytes(buffer[:4])
            if magic in (bytes.fromhex('d4c3b2a1'), bytes.fromhex('4d3cb2a1')):
                endian = '<'
            elif magic in (bytes.fromhex('a1b2c3d4'), bytes.fromhex('a1b23c4d')):
                endian = '>'
            else:
                raise ValueError('Esperado PCAP clássico de tcpdump -w -, não texto/PCAPNG.')
            ns_per_tick = 1 if magic in (bytes.fromhex('4d3cb2a1'),
                                         bytes.fromhex('a1b23c4d')) else 1000
            major, minor = struct.unpack_from(endian + 'HH', buffer, 4)
            linktype = struct.unpack_from(endian + 'I', buffer, 20)[0] & 0xFFFF
            if (major, minor) != (2, 4) or linktype != 1:
                raise ValueError('Esperado PCAP 2.4 em Ethernet; use a interface dedicada do LiDAR.')
            del buffer[:24]
        while len(buffer) >= 16:
            seconds, fraction, captured, original = struct.unpack_from(endian + 'IIII', buffer)
            if not 0 < captured <= 65535 or captured > original:
                raise ValueError('Tamanho de quadro inválido no PCAP.')
            end = 16 + captured
            if len(buffer) < end:
                break
            frame = bytes(buffer[16:end]) if captured == original else b''
            del buffer[:end]
            if timestamps:
                if fraction * ns_per_tick >= 1_000_000_000:
                    raise ValueError('Timestamp de quadro fora da faixa no PCAP.')
                yield seconds * 1_000_000_000 + fraction * ns_per_tick, frame
            else:
                yield frame


def udp_payload(frame):
    if len(frame) < 42 or frame[12:14] != bytes.fromhex('0800'):
        return b''
    ip = frame[14:]
    ihl = (ip[0] & 15) * 4
    if (ip[0] >> 4 != 4 or ihl < 20 or ip[9] != 17
            or int.from_bytes(ip[6:8], 'big') & 0x3FFF or len(ip) < ihl + 8):
        return b''
    dport, length = struct.unpack_from('!HH', ip, ihl + 2)
    ip_length = int.from_bytes(ip[2:4], 'big')
    if dport != 2368 or length != 1248 or ip_length != ihl + length or len(ip) < ip_length:
        return b''
    return ip[ihl + 8:ip_length]


class Turns:
    """Só usa voltas inteiras com os 1600 raios e a cadência angular observados."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.prev = None
        self.rays = None

    def add(self, angle, distance, stamp):
        complete = None
        if self.prev is not None:
            step = (angle - self.prev) % 36000
            if step not in (22, 23):
                self.rays = None
            elif angle < self.prev:
                if self.rays is not None and len(self.rays) == 1600:
                    complete = self.rays
                self.rays = []
        self.prev = angle
        if self.rays is not None:
            self.rays.append((angle, distance, stamp))
            if len(self.rays) > 1600:
                self.rays = None
        return complete


def live_turns(fd, *, capture_clock=False, scan_timing=False):
    capture_clock = capture_clock or scan_timing
    lib = c.CDLL(str(Path(__file__).with_name('olei_bench_decoder.so')))
    decode = lib.olei_bench_decode
    decode.argtypes = (c.c_char_p, c.c_size_t, c.POINTER(c.c_uint16), c.POINTER(c.c_uint32))
    decode.restype = c.c_int
    angles, distances = (c.c_uint16 * 150)(), (c.c_uint32 * 150)()
    turns = Turns()
    last_packet = None
    for record in ethernet_frames(fd, timestamps=capture_clock):
        if capture_clock:
            if record is None:
                yield None
                continue
            stamp, frame = record
        else:
            stamp, frame = time.monotonic_ns(), record
        if last_packet is not None and not 0 <= stamp - last_packet <= 350_000_000:
            turns.reset()
            last_packet = None
        if frame is None:
            yield None
            continue
        payload = udp_payload(frame)
        size = decode(payload, len(payload), angles, distances) if payload else -1
        if size <= 0:
            turns.reset()
            yield None
            continue
        last_packet = stamp
        for i in range(size):
            result = turns.add(angles[i], distances[i], stamp)
            if result is not None:
                window = [(a, r if 200 <= r <= 25000 else None, rx_stamp)
                          for a, r, rx_stamp in result if 4500 <= a <= 31500]
                sector_angles, ranges, rx_stamps = zip(*window)
                turn = (sector_angles, ranges)
                if scan_timing:
                    # PCAP carimba a chegada do pacote, não o instante óptico de um raio.
                    # A diferença entre cruzamentos estima o período de uma volta inteira.
                    yield rx_stamps[0], stamp - result[0][2], turn
                else:
                    yield (stamp, turn) if capture_clock else turn
        yield None
