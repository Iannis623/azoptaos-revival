#!/usr/bin/env python3
"""Package the Windows launcher and the official portable Python runtime."""

import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
RUNTIME_SHA256 = '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'
LAUNCHER = 'Play Azoptaos on Windows.cmd'
SUPPORT = ('advertisement.py', 'browser-hook.bin', 'browser_patch.py', 'default-ogre.cfg', 'directory.py',
           'host_ui.py', 'public_directory.py', 'launch.py', 'runtime.py', 'server-list/server-list.overlay', 'tunnel.py', 'windows.py')
SERVERS = ('LoginServer.exe', 'GameServer.exe')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runtime', type=Path, help='official python-3.13.17-embed-amd64.zip')
    parser.add_argument('output', type=Path, help='destination launcher ZIP')
    args = parser.parse_args()
    if sha256(args.runtime.read_bytes()).hexdigest() != RUNTIME_SHA256:
        parser.error('Use the official Python 3.13.17 Windows embeddable package (64-bit).')
    if any(not (ROOT / 'support' / name).is_file() for name in SUPPORT):
        parser.error('Build the browser hook first with python3 tools/build.py client.')
    if any(not (ROOT / 'server' / name).is_file() for name in SERVERS):
        parser.error('Build the Windows host first with python3 tools/build.py server-windows.')

    with ZipFile(args.runtime) as runtime, ZipFile(args.output, 'w', compression=ZIP_DEFLATED) as package:
        package.writestr(LAUNCHER, (ROOT / LAUNCHER).read_text(encoding='ascii').replace('\n', '\r\n'))
        package.write(ROOT / 'LICENSE', 'windows/LICENSE.txt')
        for name in runtime.namelist():
            package.writestr(f'windows/python/{name}', runtime.read(name))
        for name in SUPPORT:
            package.write(ROOT / 'support' / name, f'windows/support/{name}')
        for name in SERVERS:
            package.write(ROOT / 'server' / name, f'windows/server/{name}')
        for name in ('KITO-LEGAL', 'KITO-LICENSE', 'WINPTHREADS-LICENSE'):
            package.write(ROOT / 'third-party' / name, f'windows/server/{name}.txt')


if __name__ == '__main__':
    main()
