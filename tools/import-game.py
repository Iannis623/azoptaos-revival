#!/usr/bin/env python3
"""Copy a local Azoptaos 1.6 installation into the ignored game folder."""

import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'support'))

from browser_patch import CLIENT_SHA256

ASSETS = (
    'Azoptaos.exe', 'Campaigns.cfg', 'Character_Username.campaign', 'CustomCampaigns.cfg',
    'Items.dat', 'ItemsBonuses.cfg', 'OIS.dll', 'OgreMain.dll', 'Plugin_BSPSceneManager.dll',
    'Plugin_CgProgramManager.dll', 'Plugin_OctreeSceneManager.dll', 'Plugin_ParticleFX.dll',
    'Plugins.cfg', 'Plugins_d.cfg', 'RenderSystem_Direct3D9.dll', 'RenderSystem_GL.dll',
    'UnitEmotes.cfg', 'ad1.dat', 'azoptutorial.CAMPAIGN', 'cd1.dat', 'cd2.dat', 'cg.dll',
    'fmodex.dll', 'presetItems.cfg', 'presetUnitEmotes.cfg', 'presetad1.dat',
    'presetresources.cfg', 'presetupdate.txt', 'resources.cfg', 'update.txt',
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='folder containing Azoptaos.exe and media/')
    source = parser.parse_args().source.resolve()
    destination = ROOT / 'game'
    if destination.exists() or destination.is_symlink():
        parser.error('game/ already exists. Move it elsewhere before importing another copy.')
    if not (source / 'media').is_dir():
        parser.error('Choose the installation folder containing media/.')
    if sha256((source / 'Azoptaos.exe').read_bytes()).hexdigest() != CLIENT_SHA256:
        parser.error('This build requires the original Azoptaos 1.6 executable.')
    with TemporaryDirectory(prefix='.game-import-', dir=ROOT) as folder:
        staged = Path(folder) / 'game'
        staged.mkdir()
        for name in ASSETS:
            asset = source / name
            if asset.is_file():
                shutil.copyfile(asset, staged / name)
        shutil.copytree(source / 'media', staged / 'media',
                        ignore=shutil.ignore_patterns('Thumbs.db', '.DS_Store'))
        (staged / 'useWindowsCursor.dat').write_text('1', encoding='ascii')
        staged.rename(destination)
    print(f'Imported the game files into {destination}.')


if __name__ == '__main__':
    try:
        main()
    except OSError as error:
        raise SystemExit(str(error)) from None
