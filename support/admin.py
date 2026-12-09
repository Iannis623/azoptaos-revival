"""One-time setup and administration for the Azoptaos friend-group relay."""

import argparse
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

from advertisement import discover
from directory import DirectoryServer, initialize, register
from tunnel import relay_program, setup


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(dest='action', required=True)
    create = actions.add_parser('setup')
    create.add_argument('folder', type=Path)
    create.add_argument('relay_name')
    create.add_argument('--port', type=int, default=7000)
    create.add_argument('--bind', default='0.0.0.0')
    relay = actions.add_parser('relay')
    relay.add_argument('config', type=Path)
    serve = actions.add_parser('directory')
    serve.add_argument('database', type=Path)
    serve.add_argument('--bind', default='127.0.0.1')
    serve.add_argument('--port', type=int, default=8080)
    serve.add_argument('--tls-cert', type=Path)
    serve.add_argument('--tls-key', type=Path)
    add = actions.add_parser('register')
    add.add_argument('database', type=Path)
    add.add_argument('room')
    add.add_argument('name')
    add.add_argument('directory_url')
    add.add_argument('public_ipv4')
    add.add_argument('login_port', type=int)
    add.add_argument('world_port', type=int)
    add.add_argument('listing', type=Path)
    lookup = actions.add_parser('discover', help='look up a known IPv4 address and login UDP port')
    lookup.add_argument('ipv4')
    lookup.add_argument('login_port', nargs='?', default=40010, type=int)
    args = parser.parse_args()

    if args.action == 'setup':
        setup(args.folder.resolve(), args.relay_name, args.port, args.bind)
        print(f'Created the relay and host-access configuration in {args.folder}.')
    elif args.action == 'relay':
        config = args.config.resolve()
        binary = relay_program(Path(__file__).resolve().parents[1], 'frps')
        os.chdir(config.parent)
        os.execv(binary, [str(binary), '-c', config.name])
    elif args.action == 'register':
        register(args.database, args.listing, args.room, args.name, args.directory_url,
                 args.public_ipv4, args.login_port, args.world_port)
        print(f'Created the host listing at {args.listing}.')
    elif args.action == 'discover':
        print(discover(args.ipv4, args.login_port).join_details())
    else:
        if bool(args.tls_cert) != bool(args.tls_key):
            parser.error('Use --tls-cert and --tls-key together.')
        if not args.tls_cert and args.bind != '127.0.0.1':
            raise ValueError('The HTTP directory listener must bind to 127.0.0.1.')
        initialize(args.database)
        with DirectoryServer((args.bind, args.port), args.database, args.tls_cert, args.tls_key) as server:
            protocol = 'HTTPS' if args.tls_cert else 'HTTP'
            print(f'Azoptaos {protocol} directory listening on {args.bind}:{server.server_port}.', flush=True)
            server.serve_forever()


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except subprocess.CalledProcessError as error:
        print(error.stderr.decode(errors='replace'), file=sys.stderr)
        raise SystemExit(error.returncode) from None
    except (OSError, KeyError, TypeError, ValueError, sqlite3.Error) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1) from None
