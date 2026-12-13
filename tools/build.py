#!/usr/bin/env python3
"""Build the native browser hook and multiplayer servers for Azoptaos Revival."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SUPPORT = ROOT / 'support'
BUILD = ROOT / '.build'
KITO_REPOSITORY = 'https://github.com/kitogit/KITO.git'
KITO_REVISION = 'ac76835dc85de7e7d0d811462860edbd61e1cceb'
KITO_PATHS = ('config', 'src/client/include', 'src/server', 'deps/RakNet-3.25/Source')
SERVER_NAMES = ('LoginServer', 'GameServer')
sys.path.insert(0, str(SUPPORT))

from browser_patch import CLIENT_SHA256


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def tool(variable, default):
    return os.environ.get(variable, default)


def build_client(build):
    run(sys.executable, SUPPORT / 'browser_layout.py')
    hook = build / 'browser.o'
    run(tool('AS', 'as'), '--32', SUPPORT / 'browser.S', '-o', hook)
    objects = [hook]
    for name in ('direct_form', 'server_list', 'host_panel'):
        output = build / f'{name}.o'
        run(tool('CC', 'gcc'), '-m32', '-Os', '-ffreestanding', '-fno-pic', '-fno-pie',
            '-fno-stack-protector', '-fno-asynchronous-unwind-tables', '-fno-unwind-tables',
            '-fno-builtin', '-mno-sse', '-mno-mmx', '-mpreferred-stack-boundary=2',
            '-Wall', '-Wextra', '-Werror', '-c', SUPPORT / f'{name}.c', '-o', output)
        objects.append(output)
    image = build / 'browser-hook.bin'
    run(tool('LD', 'ld'), '-m', 'elf_i386', '-T', SUPPORT / 'browser.ld',
        '--oformat', 'binary', *objects, '-o', image)
    image.replace(SUPPORT / image.name)
    print('Built support/browser-hook.bin.', flush=True)


def check_revision(path):
    revision = subprocess.check_output(('git', '-C', path, 'rev-parse', 'HEAD'), text=True).strip()
    if revision != KITO_REVISION:
        raise ValueError(f'KITO must be checked out at {KITO_REVISION}.')
    if subprocess.check_output(('git', '-C', path, 'status', '--porcelain', '--', *KITO_PATHS)):
        raise ValueError('The selected KITO server source has local changes. Use a clean checkout.')


def checkout_kito():
    checkout = BUILD / 'kito'
    if not checkout.exists():
        with TemporaryDirectory(dir=BUILD) as folder:
            staging = Path(folder) / 'kito'
            run('git', 'init', '-q', staging)
            run('git', '-C', staging, 'remote', 'add', 'origin', KITO_REPOSITORY)
            run('git', '-C', staging, 'fetch', '--depth=1', '--filter=blob:none', 'origin', KITO_REVISION)
            run('git', '-C', staging, 'sparse-checkout', 'set', *KITO_PATHS)
            run('git', '-C', staging, 'checkout', '-q', '--detach', 'FETCH_HEAD')
            staging.rename(checkout)
    return checkout


def configure_server(source, game):
    original = (game / 'Azoptaos.exe').read_bytes()
    if sha256(original).hexdigest() != CLIENT_SHA256:
        raise ValueError('The server build needs the original Azoptaos 1.6 executable.')

    # Both RakNet services use the fixed 1.6 handshake string. Read it locally
    # so the source archive does not have to ship bytes from the game binary.
    handshake = original[0x10CEFC:0x10CF0C]
    literal = b''.join(f'\\x{byte:02x}'.encode('ascii') for byte in handshake)
    config = source / 'config/GameConfig.h'
    updated, count = re.subn(rb'(?m)^#define SERVER_PASSWORD "[^"\r\n]*"',
                            lambda _: b'#define SERVER_PASSWORD "' + literal + b'"', config.read_bytes())
    if count != 1:
        raise ValueError('The upstream handshake definition could not be located.')
    config.write_bytes(updated)


def build_server(build, kito, game, jobs, *, windows=False):
    check_revision(kito)
    source = build / 'source'
    source.mkdir()
    for relative in KITO_PATHS:
        shutil.copytree(kito / relative, source / relative)
    with (ROOT / 'server/kito.patch').open('rb') as patch:
        run('patch', '--batch', '-p1', '-d', source, stdin=patch)
    if windows:
        # KITO uses a mix of CRLF and LF. Normalize the temporary Windows build tree.
        for pattern in ('*.cpp', '*.h'):
            for path in source.rglob(pattern):
                path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n'))
        with (ROOT / 'server/windows.patch').open('rb') as patch:
            run('patch', '--batch', '--fuzz=0', '-p1', '-d', source, stdin=patch)
    configure_server(source, game)

    raknet = source / 'deps/RakNet-3.25/Source'
    compiler = tool('MINGW_CXX', 'x86_64-w64-mingw32-g++-posix') if windows else tool('CXX', 'g++')
    archiver = tool('MINGW_AR', 'x86_64-w64-mingw32-ar') if windows else tool('AR', 'ar')
    suffix = '.exe' if windows else ''
    link_options = ('-static', '-lws2_32', '-lwinmm', '-liphlpapi') if windows else ()
    common = (compiler, '-std=gnu++11', '-O1', '-fpermissive', '-pthread',
              '-I', raknet, '-I', source / 'config', '-I', source / 'src/client/include')

    def compile_raknet(file):
        output = build / file.with_suffix('.o').name
        run(*common, '-w', '-c', file, '-o', output)
        return output

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        objects = list(pool.map(compile_raknet, sorted(raknet.glob('*.cpp'))))
    library = build / 'libraknet.a'
    run(archiver, 'rcs', library, *objects)
    for name in SERVER_NAMES:
        directory = source / 'src/server' / name
        output = build / (name + suffix)
        run(*common, '-w', '-I', directory, directory / f'{name}.cpp', library, *link_options, '-o', output)
    for name in SERVER_NAMES:
        binary = name + suffix
        (build / binary).replace(ROOT / 'server' / binary)
        print(f'Built server/{binary}.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=('client', 'server', 'server-windows', 'all'))
    parser.add_argument('--game-dir', type=Path,
                        default=Path(os.environ.get('AZOPTAOS_GAME_DIR') or ROOT / 'game'))
    parser.add_argument('--kito-dir', type=Path, help='use a local checkout of the pinned KITO revision')
    parser.add_argument('--jobs', type=int, default=min(4, os.cpu_count() or 1))
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive.')
    BUILD.mkdir(exist_ok=True)
    if args.target != 'client' and not (args.game_dir / 'Azoptaos.exe').is_file():
        parser.error('Import Azoptaos 1.6 or choose its folder with --game-dir.')
    with TemporaryDirectory(dir=BUILD) as folder:
        build = Path(folder)
        if args.target in ('client', 'all'):
            build_client(build)
        if args.target != 'client':
            build_server(build, args.kito_dir or checkout_kito(), args.game_dir, args.jobs,
                         windows=args.target == 'server-windows')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from None
