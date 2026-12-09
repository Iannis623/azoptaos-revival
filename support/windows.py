"""Launch the multiplayer client with the portable Windows runtime."""

import msvcrt
import os
from pathlib import Path
import sys

# The embeddable distribution keeps the script directory off the import path.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from launch import play


def main():
    bundle = Path(sys.argv[1]).resolve()
    game = bundle / 'game'
    if not (game / 'Azoptaos.exe').is_file() or not (game / 'media').is_dir():
        raise ValueError('Extract the Windows launcher ZIP into the full game folder, beside the game folder.')

    client = bundle / '.server-list' / 'windows-client'
    client.mkdir(parents=True, exist_ok=True)
    url = os.environ.get('AZOPTAOS_DIRECTORY_URL', '').strip()
    url_file = bundle / 'directory.url'
    if not url and url_file.is_file():
        url = url_file.read_text(encoding='utf-8-sig').strip()

    with (client / 'process.lock').open('a+b') as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise ValueError('Azoptaos is already running from this folder.') from error
        if not (client / 'player/game/media').is_dir():
            print('Preparing a separate game copy. This can take a moment.', flush=True)
        status = play(client, game, None, url, bundle=bundle)
        if status:
            raise ValueError(f'The game exited with code {status}. See {client / "player/client.log"}.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1) from None
