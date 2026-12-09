# Azoptaos Revival

**[Download the full Windows game ZIP](https://github.com/Iannis623/azoptaos-revival/releases/download/v0.1.0-playtest/Azoptaos-Revival-Windows-Full.zip)** · **[Download the full Linux game ZIP](https://github.com/Iannis623/azoptaos-revival/releases/download/v0.1.0-playtest/Azoptaos.Multiplayer.-.Classic.Interface.zip)** · [Release notes](https://github.com/Iannis623/azoptaos-revival/releases/tag/v0.1.0-playtest) · [Screenshots](#screenshots)

An unofficial community revival of **Azoptaos 1.6** with player-hosted worlds, an in-game server browser, and Direct Join.

- **Play!** lists published worlds, player counts, and ping, with search, filters, and refresh.
- **Host Server** starts a world from the game and can publish its details.
- **Direct Join** accepts a host IPv4 address and UDP ports.
- The browser and hosting screens use the classic Azoptaos interface.

## Play on Windows

1. Download and extract the full Windows game ZIP on Windows 10 or 11 (64-bit).
2. Open the **Azoptaos Revival** folder and double-click **Play Azoptaos on Windows.cmd**. The download includes the game, Python runtime, and hosting tools.
3. Open **Play! → Direct Join** and enter the host’s IPv4 address, login UDP port `40010`, and world UDP port `40000`. To browse published worlds, put your shared directory URL in `directory.url` next to the launcher.

To host on Windows, open **Play! → Host Server** and choose **Start Server**. For LAN play, enter your Windows PC’s LAN IPv4 under **Local IPv4**. Windows and Linux players can join the same world using **Direct Join** with that address and UDP ports `40010` and `40000`. See [Host and join](#host-and-join) for internet play.

Already have the game extracted? You can add Windows hosting to that folder with the smaller [Windows launcher ZIP](https://github.com/Iannis623/azoptaos-revival/releases/download/v0.1.0-playtest/Azoptaos-Revival-Windows-Host-Launcher.zip).

## Play on Linux

Extract the full Linux game ZIP and run `bash 'Play Azoptaos.sh'` from the extracted folder. See the included `Read me.md` for dependencies, hosting, and setup.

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

## Host and join

1. On the host, open **Play! → Host Server**. Leave both address fields blank for a same-PC test, or set **Local IPv4** to the host’s LAN IPv4 for another player on your network.
2. Click **Start Server**, then **Join Server** when the world is running. Use **New Account** on the first visit, then sign in and create a character.
3. The other player opens **Play! → Direct Join** and enters the host address, login UDP port `40010`, and world UDP port `40000`.

For internet play, set the host’s **Public IPv4** and arrange for both UDP ports to reach it. Direct hosting behind most routers uses UDP forwarding to the host’s LAN IPv4. Keep the host’s game open while players are connected. **Stop Server** and closing the game both end the hosted session.

## Publish a listing

Set **Publish: On** to advertise on the host’s UDP endpoint. Automatic discovery in **Play!** uses an optional shared HTTPS directory.

Players can pass the directory URL to the launcher or put it in `directory.url`. A directory operator can run `bash 'Play Azoptaos.sh' directory --help` and `bash 'Play Azoptaos.sh' register --help` to set up listings. Place the listing supplied by the operator beside the launcher as `host-listing.json` to publish it from **Host Server**. Keep host listing files private.

An optional FRP relay can carry the game's two UDP streams. Install [FRP v0.72.0](https://github.com/fatedier/frp/releases/tag/v0.72.0) on the relevant machines and put `frpc` and `frps` on PATH or in the ignored `relay/` folder. Run `bash 'Play Azoptaos.sh' setup --help` for the relay configuration and `bash 'Play Azoptaos.sh' host --help` for terminal hosting options.

## Source and credits

- `support/` contains the launcher code, directory, and native browser patch.
- `server/kito.patch` adapts [KITO](https://github.com/kitogit/KITO) for the Azoptaos 1.6 multiplayer protocol and self-hosted worlds.
- `tools/` contains the local game importer and build entry point.

Azoptaos Revival is an unofficial project. The revival code is available under the [MIT license](LICENSE). See [third-party notices](NOTICE.md) for KITO, game files, and dependency provenance.
