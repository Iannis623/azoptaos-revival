"""Start the in-game browser or a player-hosted world."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
import shutil
import signal
import secrets
from http.client import HTTPException
import public_directory
import struct
from subprocess import TimeoutExpired
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
import unicodedata

from advertisement import Advertisement, unicast_address, udp_port, world_status
from browser_patch import install
from directory import REFRESH_SECONDS as HEARTBEAT_SECONDS, announce, base_url, endpoint, list_rooms
from host_ui import HOST_REQUEST, HOST_STATUS, InGameHost
from runtime import server_executable, start_client, start_server, write_atomic
from tunnel import PORTS, RelayAccess, identifier, relay_program, secret, start


SNAPSHOT = 'servers.dat'
REFRESH_REQUEST = 'servers.refresh'
REFRESH_SECONDS = 5
REFRESH_CHECK_SECONDS = 0.2
MAX_WORLDS = 32


def stage(source, player, *, copy_assets=False):
    if source.is_relative_to(player) or player.is_relative_to(source):
        raise ValueError('Choose an Azoptaos installation outside this launcher’s player folder.')
    if not (source / 'media').is_dir():
        raise ValueError('Choose the Azoptaos folder containing Azoptaos.exe and media.')

    client = install((source / 'Azoptaos.exe').read_bytes())
    game = player / 'game'
    folders = [game / 'screenshots']
    if not copy_assets:
        folders.extend(player / name for name in ('home', 'cache', 'config', 'data'))
    for path in folders:
        path.mkdir(parents=True, exist_ok=True)

    excluded = {'azoptaos.exe', 'azoptaos.tmp', 'ogre.cfg', 'ogre.log', 'screenshots',
                'play azoptaos offline.sh', 'localip.txt', 'localip.tmp', 'settings2.dat', SNAPSHOT, 'servers.tmp',
                'resources.cfg', 'server-list', REFRESH_REQUEST, HOST_REQUEST, HOST_STATUS, 'host.tmp'}
    for asset in source.iterdir():
        if asset.name.startswith('.') or asset.name.casefold() in excluded:
            continue
        target = game / asset.name
        if target.exists() or target.is_symlink():
            continue
        if copy_assets:
            with TemporaryDirectory(dir=game) as temporary:
                staged = Path(temporary) / asset.name
                if asset.is_dir():
                    shutil.copytree(asset, staged)
                else:
                    shutil.copyfile(asset, staged)
                staged.rename(target)
        elif asset.is_file() and asset.suffix.lower() in {'.cfg', '.dat', '.campaign', '.txt'}:
            shutil.copyfile(asset, target)
        else:
            target.symlink_to(asset, target_is_directory=asset.is_dir())

    write_atomic(game / 'Azoptaos.exe', client)
    if not (game / 'ogre.cfg').exists():
        write_atomic(game / 'ogre.cfg', Path(__file__).with_name('default-ogre.cfg').read_bytes())
    write_atomic(game / 'localIP.txt', b'127.0.0.1'.ljust(32, b'\0'))
    write_atomic(game / SNAPSHOT, b'')
    (game / REFRESH_REQUEST).unlink(missing_ok=True)
    catalog = Path(__file__).with_name('server-list')
    assets = game / catalog.name
    assets.mkdir(exist_ok=True)
    for asset in catalog.iterdir():
        write_atomic(assets / asset.name, asset.read_bytes())
    resources = (source / 'resources.cfg').read_bytes().rstrip()
    write_atomic(game / 'resources.cfg', resources + b'\r\nFileSystem=server-list\r\n')
    return game


def encode_world(room):
    _identifier, name, address, login_port, world_port = room
    players, capacity, latency = world_status(address, world_port)
    ascii_name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode('ascii')
    caption = ''.join(char for char in ascii_name if 32 <= ord(char) <= 126).strip()[:29] or address
    stats = (65535 if value is None else value for value in (players, capacity, latency))
    return struct.pack('<16sHHHHH6x32s', address.encode(), login_port, world_port, *stats, caption.encode())


def refresh(game, url, previous=None):
    try:
        rooms = list_rooms(url) if url else ()
    except (OSError, HTTPException, KeyError, TypeError, ValueError, AttributeError) as error:
        print(f'Could not load hosted worlds: {error}', file=sys.stderr, flush=True)
        rooms = []
    rooms_by_endpoint = {}
    for room in rooms:
        rooms_by_endpoint.setdefault(room[2:], room)
    with ThreadPoolExecutor(max_workers=12) as pool:
        payload = b''.join(pool.map(encode_world, tuple(rooms_by_endpoint.values())[:MAX_WORLDS]))
    if payload != previous:
        write_atomic(game / SNAPSHOT, payload)
        if previous is None or len(previous) != len(payload):
            print(f'In-game browser has {len(payload) // 64} published world(s).', flush=True)
    return payload


def play(runtime, source, proton, url, *, bundle=None):
    player = runtime / 'player'
    bundle = bundle or Path(__file__).resolve().parents[1]
    if url:
        url = base_url(url)
    elif (listing := bundle / 'host-listing.json').is_file():
        try:
            url = base_url(json.loads(listing.read_text(encoding='utf-8'))['directory'])
        except (OSError, KeyError, TypeError, ValueError, AttributeError) as error:
            print(f'Could not read the hosting directory: {error}', file=sys.stderr, flush=True)
    else:
        url = public_directory.PUBLIC_URL
    game = stage(source, player, copy_assets=proton is None)
    with ExitStack() as stack:
        stack.enter_context(InGameHost(bundle, runtime.parent / 'host', game, host,
                                       shared=url == public_directory.PUBLIC_URL))
        client = start_client(stack, proton, player)
        refresh_request = game / REFRESH_REQUEST
        snapshot = b''
        next_refresh = 0
        while client.poll() is None:
            manual = refresh_request.exists()
            if manual or (url and time.monotonic() >= next_refresh):
                snapshot = refresh(game, url, snapshot)
                if manual:
                    refresh_request.unlink(missing_ok=True)
                next_refresh = time.monotonic() + REFRESH_SECONDS
            try:
                return client.wait(timeout=REFRESH_CHECK_SECONDS)
            except TimeoutExpired:
                pass
        return client.returncode


def host(bundle, runtime, arguments, *, stop=None, on_ready=None):
    stop = stop or Event()
    parser = argparse.ArgumentParser(prog='Play Azoptaos.sh host')
    parser.add_argument('--public-ip', help='IPv4 address friends use to join')
    parser.add_argument('--bind', help='local IPv4 address to bind to when hosting directly')
    parser.add_argument('--name', help='world name')
    parser.add_argument('--login-port', type=udp_port, help='public login UDP port (default 40010)')
    parser.add_argument('--world-port', type=udp_port, help='public world UDP port (default 40000)')
    parser.add_argument('--relay-access', type=Path, help='optional relay access configuration')
    parser.add_argument('--room', type=identifier, help='relay world identifier (default azoptaos)')
    parser.add_argument('--publish', action='store_true',
                        help='list this world and your public IPv4 in the shared Azoptaos directory')
    parser.add_argument('--listing', type=Path, help='optional directory listing configuration')
    parser.add_argument('--advertise', action=argparse.BooleanOptionalAction, default=True,
                        help='publish on the login UDP port and, when configured, in the directory (default on)')
    options = parser.parse_args(arguments)

    url = token = None
    address, login_port, world_port = options.public_ip, options.login_port, options.world_port
    name, room = options.name, options.room or 'azoptaos'
    if options.publish:
        if options.listing or options.relay_access or not options.advertise:
            raise ValueError('Use --publish only for a directly hosted, advertised world.')
        if name and (not name.isascii() or len(name.strip()) > 29):
            raise ValueError('Use up to 29 ASCII characters for the public name.')
        if any(p and p < 1024 for p in (login_port, world_port)):
            raise ValueError('Use public UDP ports from 1024 to 65535.')
        detected, local = public_directory.detect()
        if address and address != detected:
            raise ValueError('Public IP differs. Clear Public IPv4 or turn Publish off.')
        address = detected
        options.bind = options.bind or local
        if IPv4Address(options.bind).is_loopback:
            raise ValueError('Clear Local IPv4 to publish, or turn Publish off.')
        url, token = public_directory.PUBLIC_URL, secrets.token_hex(32)
    elif options.listing:
        listing = json.loads(options.listing.read_text(encoding='utf-8'))
        url = base_url(listing['directory'])
        token, room = secret(listing['token']), identifier(listing['room'])
        listed = endpoint(listing['address'], listing['loginPort'], listing['worldPort'], url)
        if any(value is not None and value != expected
               for value, expected in zip((address, login_port, world_port), listed)):
            raise ValueError('The public IPv4 must match the directory listing.')
        address, login_port, world_port = listed
        name = name or listing.get('name', room)
    if not address:
        raise ValueError('Supply --public-ip or --listing.')

    advertised = Advertisement.create(name or 'Azoptaos', address, login_port or PORTS['login'],
                                      world_port or PORTS['world'])
    access = RelayAccess.load(options.relay_access.resolve()) if options.relay_access else None
    bind = unicast_address(options.bind or ('127.89.0.2' if access else advertised.address))
    if access and not IPv4Address(bind).is_loopback:
        raise ValueError('A relayed world must use a loopback bind address.')
    if not options.advertise:
        url = None
    for service in ('LoginServer', 'GameServer'):
        if not server_executable(bundle, service).is_file():
            if os.name == 'nt':
                raise ValueError('Extract the latest Windows launcher ZIP into this game folder.')
            raise ValueError('Build the host with python3 tools/build.py server.')
    relay_binary = relay_program(bundle, 'frpc') if access else None

    def send_listing(action):
        if options.publish:
            public_directory.update(advertised, token, action)
        else:
            announce(url, room, token, action)

    with ExitStack() as stack:
        login = start_server(stack, bundle, runtime, bind, 'LoginServer',
                             'Server started, waiting for connections.',
                             advertised.response() if options.advertise else '', stop=stop)
        world = start_server(stack, bundle, runtime, bind, 'GameServer',
                             'Connected to main server. Starting server.',
                             publish_population=options.advertise, stop=stop)
        services = [login, world]
        if access:
            services.append(start(stack, relay_binary, runtime, access, room, bind,
                                  (advertised.login, advertised.world)))
        print(advertised.join_details(), flush=True)
        if options.advertise:
            print('World advertisement is enabled on the login UDP port.', flush=True)
        if on_ready:
            message = 'Server is running - unlisted'
            if url:
                message = 'Server is running - publishing...'
            elif options.advertise:
                message = 'Server is running - published by address'
            on_ready(message, bind, advertised)
        try:
            next_heartbeat = 0
            published = False
            while not stop.is_set() and all(service.poll() is None for service in services):
                if url and time.monotonic() >= next_heartbeat:
                    try:
                        send_listing('heartbeat')
                        if not published:
                            print(f'Internet world listed as {advertised.name}.', flush=True)
                            if on_ready:
                                on_ready('Server is running - published in the directory', bind, advertised)
                        published = True
                        next_heartbeat = time.monotonic() + (public_directory.INTERVAL if options.publish else HEARTBEAT_SECONDS)
                    except OSError as error:
                        print(f'Could not publish the world: {error}', file=sys.stderr, flush=True)
                        if on_ready:
                            on_ready('Directory unavailable - join by address', bind, advertised)
                        published = False
                        next_heartbeat = time.monotonic() + 5
                stop.wait(0.3)
            if not stop.is_set():
                raise SystemExit('A hosting process stopped. Check the host logs.')
        finally:
            if url:
                try:
                    send_listing('unlist')
                except OSError as error:
                    print(f'The listing will expire automatically: {error}', file=sys.stderr, flush=True)


def stop_process(_signum, _frame):
    raise SystemExit(143)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, stop_process)
    try:
        mode, bundle, runtime, *arguments = sys.argv[1:]
        bundle, runtime = Path(bundle).resolve(), Path(runtime).resolve()
        if mode == 'host':
            host(bundle, runtime, arguments)
        else:
            source, proton, url = arguments
            raise SystemExit(play(runtime, Path(source).resolve(), Path(proton).resolve(), url, bundle=bundle))
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except (OSError, HTTPException, KeyError, TypeError, ValueError, AttributeError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1) from None
