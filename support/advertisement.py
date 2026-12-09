"""Publish and look up a world through its RakNet 3.25 login UDP port."""

from dataclasses import dataclass
from ipaddress import IPv4Address
import os
import socket
from time import monotonic

from directory import room_name


TAG = 'AZOPTAOS-DIRECT/1'
OFFLINE_MAGIC = bytes.fromhex('00 ff 00 ff fe fe fe fe fd fd fd fd 78 56 34 12')
OFFLINE_PING = b'\x01'
OFFLINE_PONG = b'\x1a'


def unicast_address(value):
    ip = IPv4Address(value)
    if ip.is_unspecified or ip.is_multicast or ip.is_reserved:
        raise ValueError('Enter a unicast IPv4 address.')
    return str(ip)


def udp_port(value):
    port = int(value)
    if not 1 <= port <= 65535:
        raise ValueError('UDP ports must be between 1 and 65535.')
    return port


@dataclass(frozen=True)
class Advertisement:
    name: str
    address: str
    login: int
    world: int

    @classmethod
    def create(cls, name, address, login, world):
        login, world = udp_port(login), udp_port(world)
        if login == world:
            raise ValueError('Choose distinct UDP ports for login and the world.')
        return cls(room_name(name), unicast_address(address), login, world)

    def response(self):
        return f'{TAG}\n{self.address}\n{self.login}\n{self.world}\n{self.name}'

    def join_details(self):
        return f'{self.name}\nIPv4 address: {self.address}\nLogin UDP: {self.login}\nWorld UDP: {self.world}'


def offline_ping(address, port, timeout):
    echo = os.urandom(4) + OFFLINE_MAGIC
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.settimeout(timeout)
        probe.connect((address, port))
        sent = monotonic()
        probe.send(OFFLINE_PING + echo)
        answer = probe.recv(512)
    header = OFFLINE_PONG + echo
    if not answer.startswith(header):
        raise ValueError('The endpoint did not return a valid Azoptaos ping reply.')
    return answer[len(header):], min(65534, round((monotonic() - sent) * 1000))


def discover(address, port, timeout=3):
    payload, _ping = offline_ping(unicast_address(address), udp_port(port), timeout)
    fields = payload.decode('utf-8').split('\n')
    if len(fields) != 5 or fields[0] != TAG:
        raise ValueError('The endpoint is reachable but has no Azoptaos advertisement.')
    _, published_address, login, world, name = fields
    return Advertisement.create(name, published_address, login, world)


def world_status(address, port):
    """Return world population and round-trip time, using None for unavailable values."""
    try:
        payload, ping = offline_ping(address, port, 0.65)
    except (OSError, ValueError):
        return None, None, None
    fields = payload.split(b'\n')
    if len(fields) == 3 and fields[0] == b'AZOPTAOS-POP/1' and all(
            1 <= len(field) <= 5 and field.isdigit() for field in fields[1:]):
        players, capacity = map(int, fields[1:])
        if 0 <= players <= capacity < 65535 and capacity:
            return players, capacity, ping
    return None, None, ping
