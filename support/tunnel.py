"""Host-side TLS forwarding for the two public Azoptaos UDP ports."""

from dataclasses import dataclass
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time


PORTS = {'login': 40010, 'world': 40000}
PUBLIC_PORT_START = 41000
PUBLIC_PORT_END = 41127
ROOM_ID = re.compile(r'[a-z0-9][a-z0-9-]{0,39}')
HOST = re.compile(r'[A-Za-z0-9][A-Za-z0-9.-]{0,252}')
TOKEN = re.compile(r'[A-Za-z0-9_-]{43}')


def relay_program(bundle, name):
    if os.name == 'nt':
        name += '.exe'
    local = bundle / 'relay' / name
    if local.is_file() and os.access(local, os.X_OK):
        return local
    installed = shutil.which(name)
    if installed:
        return Path(installed).resolve()
    raise ValueError(f'Install FRP and put {name} on PATH or in the relay folder.')


def identifier(value):
    if not isinstance(value, str) or not ROOM_ID.fullmatch(value):
        raise ValueError('Room IDs use up to 40 lowercase letters, digits or hyphens.')
    return value


def host_name(value):
    if not isinstance(value, str) or not HOST.fullmatch(value) or '..' in value:
        raise ValueError('Enter the public IPv4 address or DNS name of the relay.')
    return value


def port_number(value):
    port = int(value)
    if not 1 <= port <= 65535:
        raise ValueError('The relay port must be between 1 and 65535.')
    return port


def secret(value):
    if not isinstance(value, str) or not TOKEN.fullmatch(value):
        raise ValueError('The host configuration contains an invalid credential.')
    return value


def write_private(path, value):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as output:
        json.dump(value, output, indent=2)
        output.write('\n')


@dataclass(frozen=True)
class RelayAccess:
    relay: str
    port: int
    relay_token: str
    certificate: Path

    @classmethod
    def load(cls, path):
        data = json.loads(path.read_text(encoding='utf-8'))
        certificate = (path.parent / data['certificate']).resolve()
        if not certificate.is_file():
            raise ValueError(f'Could not find the relay certificate at {certificate}.')
        return cls(host_name(data['relay']), port_number(data['port']), secret(data['relayToken']), certificate)

    def frpc(self, room, address, public_ports):
        room = identifier(room)
        config = {
            'serverAddr': self.relay,
            'serverPort': self.port,
            'auth': {'method': 'token', 'token': self.relay_token},
            'transport': {'tls': {'enable': True, 'trustedCaFile': str(self.certificate), 'serverName': self.relay}},
        }
        config['proxies'] = [
            {'name': f'{room}-{service}', 'type': 'udp', 'localIP': address, 'localPort': port,
             'remotePort': public_port(remote_port)}
            for (service, port), remote_port in zip(PORTS.items(), public_ports, strict=True)
        ]
        return config


def public_port(value):
    port = port_number(value)
    if not PUBLIC_PORT_START <= port <= PUBLIC_PORT_END:
        raise ValueError(f'Public world ports must be between {PUBLIC_PORT_START} and {PUBLIC_PORT_END}.')
    return port


def setup(path, relay, port, bind='0.0.0.0'):
    relay = host_name(relay)
    port = port_number(port)
    bind = str(IPv4Address(bind))
    try:
        IPv4Address(relay)
    except ValueError:
        san = f'DNS:{relay}'
    else:
        san = f'IP:{relay}'
    path.mkdir(mode=0o700)
    certificate = path / 'relay.crt'
    private_key = path / 'relay.key'
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:3072', '-sha256', '-days', '825', '-nodes',
                    '-keyout', str(private_key), '-out', str(certificate), '-subj', f'/CN={relay}',
                    '-addext', f'subjectAltName={san}'], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.PIPE)
    private_key.chmod(0o600)
    token = secrets.token_urlsafe(32)
    write_private(path / 'relay.json', {
        'bindPort': port,
        'bindAddr': bind,
        'proxyBindAddr': bind,
        'allowPorts': [{'start': PUBLIC_PORT_START, 'end': PUBLIC_PORT_END}],
        'maxPortsPerClient': 2,
        'auth': {'method': 'token', 'token': token},
        'transport': {'tls': {'force': True, 'certFile': 'relay.crt', 'keyFile': 'relay.key'}},
    })
    write_private(path / 'relay-access.json', {
        'relay': relay, 'port': port, 'relayToken': token, 'certificate': 'relay.crt',
    })


def start(stack, binary, runtime, access, room, address, public_ports):
    config = runtime / f'{room}-tunnel.json'
    log = runtime / f'{room}-tunnel.log'
    config.unlink(missing_ok=True)
    write_private(config, access.frpc(room, address, public_ports))
    stack.callback(config.unlink, missing_ok=True)
    output = stack.enter_context(log.open('w', encoding='utf-8'))
    process = subprocess.Popen([str(binary), '-c', str(config)], stdout=output, stderr=subprocess.STDOUT)
    stack.callback(process.terminate)
    located = f'{room}-'
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline and process.poll() is None:
        messages = log.read_text(encoding='utf-8', errors='replace').lower().splitlines()
        if sum('start proxy success' in line and located in line for line in messages) >= len(PORTS):
            return process
        time.sleep(0.1)
    raise OSError(f'Tunnel for {room} did not start. See {log}.')
