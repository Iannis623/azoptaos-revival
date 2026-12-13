# Azoptaos Revival

**[Download for Windows (64-bit)](https://github.com/Iannis623/azoptaos-revival/releases/download/v0.2.0-playtest/Azoptaos-Revival-Windows-Public-Full.zip)** · **[Download for Linux (x86-64)](https://github.com/Iannis623/azoptaos-revival/releases/download/v0.2.0-playtest/Azoptaos-Revival-Linux-Public-Full.zip)** · [Release notes](https://github.com/Iannis623/azoptaos-revival/releases/tag/v0.2.0-playtest) · [Screenshots](#screenshots)

Azoptaos Revival is an unofficial community revival of **Azoptaos 1.6**. Windows and Linux players can host worlds and play together. Choose **Play!** to see published servers, player counts and ping. Click **Join** beside a world to connect. The browser uses a shared public directory automatically. You don't need a directory URL, invitation file or VPN.

## Install or update

| Platform | Full game with hosting | Update an existing v0.1.0 full bundle | Launch |
| --- | --- | --- | --- |
| Windows 10 or 11 (64-bit) | [Windows ZIP](https://github.com/Iannis623/azoptaos-revival/releases/download/v0.2.0-playtest/Azoptaos-Revival-Windows-Public-Full.zip) | [Windows update](https://github.com/Iannis623/azoptaos-revival/releases/download/v0.2.0-playtest/Azoptaos-Revival-Windows-Public-Update.zip) | Double-click **Play Azoptaos on Windows.cmd** |
| Linux (x86-64) | [Linux ZIP](https://github.com/Iannis623/azoptaos-revival/releases/download/v0.2.0-playtest/Azoptaos-Revival-Linux-Public-Full.zip) | [Linux update](https://github.com/Iannis623/azoptaos-revival/releases/download/v0.2.0-playtest/Azoptaos-Revival-Linux-Public-Update.zip) | Run `bash 'Play Azoptaos.sh'` |

**New installation** - Extract the full ZIP into a writable folder before launching. The Windows bundle includes Python and both hosting services. Linux requires Steam's Proton Experimental, Bash, Python 3.10+, Bubblewrap and `flock`. Linux hosting also requires glibc 2.38 and libstdc++ with `GLIBCXX_3.4.32`.

**Updating** - Close the game and server. Make a copy of the previous full installation, then merge the matching update ZIP into that copy beside the launcher. Allow existing files to be replaced. Keep `.server-list` for saves and settings. If your Windows version only has the old join-only launcher, use the full Windows download. Both hosts and guests should update.

[Source ZIP](https://github.com/Iannis623/azoptaos-revival/releases/download/v0.2.0-playtest/Azoptaos-Revival-Public-Source.zip) · [SHA-256 checksums](https://github.com/Iannis623/azoptaos-revival/releases/download/v0.2.0-playtest/Azoptaos-Revival-Public-SHA256.txt)

## Host and join

1. Open **Play! > Host Server** and enter a world name.
2. Leave both IPv4 fields blank and switch **Publish** on to list your world publicly. Click **Start Server** and wait for confirmation.
3. Choose **Join Server** on the host. Keep the game open while you play.
4. Other players open **Play!**, find the world and click **Join**. Use **Refresh** to check immediately, or filter by name, online players or open slots.
5. On your first visit, choose **New Account** and create a profile on that host. Use a unique password for each player-run world.

**Internet hosting** - Players connect directly to your PC. Allow UDP `40010` (login) and `40000` (world) through the firewall and forward both ports to your PC if you're behind a router. A world can appear in the browser even when incoming connections are blocked. Carrier-grade NAT may require a public IPv4 from your ISP or a separate relay.

**Unlisted and LAN play** - Publish defaults to off. With blank fields, an unlisted world runs on this PC only. For LAN play, enter the host's LAN address in **Local IPv4**. Friends can use **Play! > Direct Join** with that address and both ports. Anyone who knows a reachable address and ports can still connect to an unlisted server.

## Public server directory

The [Azoptaos directory](https://azoptaos-revival-directory.alert-fig-5216.chatgpt.site/v1/instances) shows active listings. Publishing makes the world name, public IPv4 address and UDP ports visible to everyone. The browser checks the world directly for player counts and ping. Game traffic, profiles and saves stay with the host.

- The list refreshes every five seconds and is empty when nobody is publishing.
- Hosts renew their listing every 15 seconds. **Stop Server** or closing the game removes it. After a lost connection, the listing expires in 65 seconds.
- The directory supports 32 simultaneous worlds, with up to four per public IPv4 address.
- If you previously configured a custom directory, move `directory.url` and `host-listing.json` aside, clear `AZOPTAOS_DIRECTORY_URL` and restart to use the built-in list. **Direct Join** also works when the directory is offline.

## Screenshots

| Server browser | Host Server |
| --- | --- |
| ![Server browser with search, filters, player counts, and Join buttons](screenshots/server-browser.png) | ![Host Server setup with world name, IPv4 fields, and publishing controls](screenshots/host-server.png) |

| Direct Join | Multiplayer playtest |
| --- | --- |
| ![Direct Join prompt for the host’s IPv4 address](screenshots/direct-join.png) | ![Two players and their chat in a snowy Azoptaos world](screenshots/multiplayer.png) |

## Build from source

Use Linux x86-64 with Steam’s Proton Experimental, Bash, Python 3.10 or later, Bubblewrap, and `flock`. Building requires GCC and GNU binutils. Hosting also requires a C++ compiler, Git, and GNU patch.

Provide your own Azoptaos 1.6 files. The importer accepts the folder containing the executable and the `media/` directory, verifies the supported executable by SHA-256, and copies the files into an ignored local folder.

```bash
python3 tools/import-game.py /path/to/azoptaos-1.6
python3 tools/build.py all
bash 'Play Azoptaos.sh'
```

Use `python3 tools/build.py client` if you only plan to join. Use `python3 tools/build.py server` to rebuild just the host services. The server build fetches a pinned KITO revision. An existing clean checkout of that revision can be selected with `--kito-dir`.

You can use an existing installation directly by setting `AZOPTAOS_GAME_DIR` to its path. For a custom Steam library, set `AZOPTAOS_PROTON_DIR` to the Proton Experimental `files` directory. The launcher stages the patched client and keeps saves, settings, and logs under `.server-list/`.

For Windows hosting, build with `python3 tools/build.py server-windows` using MinGW-w64. See [the packaging script](tools/package-windows.py) for the required embeddable Python version. For command-line public hosting on Linux, run `bash 'Play Azoptaos.sh' host --publish --name 'Moon Valley'`.

## Optional custom directories

To use your own directory, place its URL in `directory.url` beside the launcher. Operators can run `bash 'Play Azoptaos.sh' directory --help` and `bash 'Play Azoptaos.sh' register --help` for the older registration-based server. Hosts can use the operator's private `host-listing.json` to publish there.

An optional FRP relay can carry the game's two UDP streams. Install [FRP v0.72.0](https://github.com/fatedier/frp/releases/tag/v0.72.0) on the relevant machines and put `frpc` and `frps` on PATH or in the ignored `relay/` folder. Run `bash 'Play Azoptaos.sh' setup --help` for the relay configuration and `bash 'Play Azoptaos.sh' host --help` for terminal hosting options.

## Source and credits

- [public-directory/](public-directory/) contains the shared service, database schema and tests.
- `support/` contains the launcher code, directory, and native browser patch.
- `server/kito.patch` adapts [KITO](https://github.com/kitogit/KITO) for the Azoptaos 1.6 multiplayer protocol and self-hosted worlds.
- `tools/` contains the local game importer and build entry point.

Azoptaos Revival is an unofficial project. The revival code is available under the [MIT license](LICENSE). See [third-party notices](NOTICE.md) for KITO, game files, and dependency provenance.
