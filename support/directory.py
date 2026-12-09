"""Public world listings with authenticated host heartbeats."""

from contextlib import closing
from hashlib import sha256
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address
import json
import re
import secrets
import sqlite3
import ssl
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

from tunnel import identifier, port_number, secret, write_private


LEASE_SECONDS = 120
REFRESH_SECONDS = 40
MAX_ENTRIES = 32


def base_url(value):
    parsed = urlsplit(value.strip())
    loopback = parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1')
    if ((parsed.scheme != 'https' and not loopback) or not parsed.hostname
            or parsed.username or parsed.password or parsed.query or parsed.fragment):
        raise ValueError('Enter an HTTPS directory URL. HTTP is available for loopback tests.')
    return parsed.geturl().rstrip('/')


def room_name(value):
    if (not isinstance(value, str) or not 1 <= len(value.strip()) <= 60
            or any(not char.isprintable() for char in value)):
        raise ValueError('Enter a world name of up to 60 printable characters.')
    return value.strip()


def endpoint(address, login, world, url):
    ip = IPv4Address(address)
    local_test = urlsplit(url).hostname in ('localhost', '127.0.0.1') and ip.is_loopback
    if not local_test and (not ip.is_global or ip.is_multicast or ip.is_reserved):
        raise ValueError('Public worlds need a routable IPv4 address.')
    login, world = port_number(login), port_number(world)
    if login == world:
        raise ValueError('Choose distinct UDP ports for login and the world.')
    return str(ip), login, world


def initialize(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('''CREATE TABLE IF NOT EXISTS rooms (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, address TEXT NOT NULL,
            login_port INTEGER NOT NULL, world_port INTEGER NOT NULL,
            token_hash TEXT NOT NULL, last_seen REAL
        )''')


def register(database, config, room, name, url, address, login, world):
    room, name, url = identifier(room), room_name(name), base_url(url)
    address, login, world = endpoint(address, login, world, url)
    initialize(database)
    token = secrets.token_urlsafe(32)
    written = False
    try:
        with closing(sqlite3.connect(database)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            occupied = db.execute('''SELECT id FROM rooms WHERE address = ?
                AND (login_port IN (?, ?) OR world_port IN (?, ?))''', (address, login, world, login, world)).fetchone()
            if occupied:
                raise ValueError(f'These UDP ports overlap the registered world {occupied[0]}.')
            db.execute('INSERT INTO rooms VALUES (?, ?, ?, ?, ?, ?, NULL)',
                       (room, name, address, login, world, sha256(token.encode()).hexdigest()))
            write_private(config, {'directory': url, 'room': room, 'name': name, 'address': address,
                                   'loginPort': login, 'worldPort': world, 'token': token})
            written = True
    except (OSError, sqlite3.Error):
        if written:
            config.unlink(missing_ok=True)
        raise


class DirectoryServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, database, certificate=None, private_key=None):
        self.database = database
        self.tls = None
        if certificate is not None:
            self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            self.tls.load_cert_chain(certificate, private_key)
        super().__init__(address, DirectoryRequest)

    def process_request_thread(self, request, client_address):
        if self.tls:
            request.settimeout(8)
            try:
                request = self.tls.wrap_socket(request, server_side=True)
            except OSError:
                self.shutdown_request(request)
                return
        super().process_request_thread(request, client_address)


class DirectoryRequest(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(8)
        super().setup()

    def response(self, status, payload=b''):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def bearer(self):
        scheme, _, token = self.headers.get('Authorization', '').partition(' ')
        return token.encode('ascii') if scheme == 'Bearer' and re.fullmatch(r'[A-Za-z0-9_-]{43}', token) else b''

    def do_GET(self):
        if self.path != '/v1/instances':
            return self.response(404)
        with closing(sqlite3.connect(self.server.database)) as db:
            rows = db.execute('''SELECT id, name, address, login_port, world_port FROM rooms
                WHERE last_seen >= ? ORDER BY name COLLATE NOCASE, id LIMIT ?''',
                              (time.time() - LEASE_SECONDS, MAX_ENTRIES)).fetchall()
        listing = [{'id': room, 'name': name, 'address': address, 'loginPort': login, 'worldPort': world}
                   for room, name, address, login, world in rows]
        self.response(200, json.dumps(listing).encode())

    def do_POST(self):
        match = re.fullmatch(r'/v1/instances/([a-z0-9][a-z0-9-]{0,39})/(heartbeat|unlist)', self.path)
        if not match:
            return self.response(404)
        if self.headers.get('Content-Length') not in (None, '0') or self.headers.get('Transfer-Encoding'):
            return self.response(400)
        token = self.bearer()
        if not token:
            return self.response(401)
        room, action = match.groups()
        with closing(sqlite3.connect(self.server.database)) as db, db:
            row = db.execute('SELECT token_hash FROM rooms WHERE id = ?', (room,)).fetchone()
            if not row or not compare_digest(row[0], sha256(token).hexdigest()):
                return self.response(401)
            last_seen = time.time() if action == 'heartbeat' else None
            db.execute('UPDATE rooms SET last_seen = ? WHERE id = ?', (last_seen, room))
        self.response(204)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(url, token=None, action=None):
    headers = {'Authorization': f'Bearer {secret(token)}'} if token else {}
    data = b'' if action else None
    return build_opener(NoRedirect(), HTTPSHandler()).open(Request(url, data=data, headers=headers), timeout=5)


def list_rooms(url):
    url = base_url(url)
    with request(url + '/v1/instances') as response:
        raw = response.read(32769)
    if len(raw) > 32768:
        raise ValueError('The world list is too large.')
    rows = json.loads(raw)
    if not isinstance(rows, list) or len(rows) > MAX_ENTRIES:
        raise ValueError('The world list is invalid.')
    return [(identifier(row['id']), room_name(row['name']),
             *endpoint(row['address'], row['loginPort'], row['worldPort'], url)) for row in rows]


def announce(url, room, token, action):
    endpoint = base_url(url) + f'/v1/instances/{identifier(room)}/{action}'
    with request(endpoint, token, action) as response:
        if response.status != 204:
            raise OSError('The directory did not accept the room update.')
