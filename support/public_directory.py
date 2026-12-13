"""Opt-in public listing for Azoptaos Revival. Credentials last one host session."""
from http.client import HTTPSConnection, HTTPException
import json
from urllib.parse import urlsplit
from directory import endpoint

PUBLIC_URL = 'https://azoptaos-revival-directory.alert-fig-5216.chatgpt.site'
INTERVAL = 15


def post(data):
    # The game only understands IPv4. Use this same route to select the local bind IP.
    connection = HTTPSConnection(urlsplit(PUBLIC_URL).hostname, timeout=5,
                                 source_address=('0.0.0.0', 0))
    try:
        connection.connect()
        local = connection.sock.getsockname()[0]
        connection.request('POST', '/v1/instances', json.dumps(data).encode('ascii'),
                           {'Content-Type': 'application/json'})
        response = connection.getresponse()
        if response.status != 200:
            raise OSError(f'Directory returned HTTP {response.status}')
        return json.loads(response.read(2048)), local
    except (HTTPException, ValueError) as error:
        raise OSError('Invalid directory response') from error
    finally:
        connection.close()


def detect():
    try:
        reply, local = post({'probe': True})
        public, _, _ = endpoint(reply['address'], 40010, 40000, PUBLIC_URL)
        return public, local
    except (KeyError, TypeError, OSError, ValueError) as error:
        raise ValueError('Public IPv4 unavailable. Retry or switch Publish off.') from error


def update(world, token, action):
    reply, _ = post(dict(name=world.name, loginPort=world.login, worldPort=world.world,
                         token=token, remove=action == 'unlist'))
    if reply != {'ok': True}:
        raise OSError('The directory did not accept the listing.')
