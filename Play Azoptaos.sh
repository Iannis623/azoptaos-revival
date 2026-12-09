#!/usr/bin/env bash
set -euo pipefail

bundle=$(cd -- "$(dirname -- "$0")" && pwd -P)
source=${AZOPTAOS_GAME_DIR:-"$bundle/game"}
proton=${AZOPTAOS_PROTON_DIR:-}
runtime="$bundle/.server-list"
host_runtime="$runtime/host"

usage() {
    printf 'Usage: %s [DIRECTORY_URL]\n       %s host --help\n       %s {discover|setup|relay|directory|register} --help\n' "$0" "$0" "$0"
}

case ${1:-} in
    discover|setup|relay|directory|register)
        PYTHONDONTWRITEBYTECODE=1 exec python3 "$bundle/support/admin.py" "$@" ;;
    host)
        shift
        mode=host
        runtime="$host_runtime"
        if [[ ${1:-} == --help || ${1:-} == -h || $# == 0 ]]; then
            PYTHONDONTWRITEBYTECODE=1 exec python3 "$bundle/support/launch.py" "$mode" "$bundle" "$runtime" --help
        fi
        arguments=("$@")
        extra_binds=()
        display=() ;;
    --help|-h)
        usage
        exit 0 ;;
    *)
        if [[ $# -gt 1 ]]; then usage >&2; exit 2; fi
        mode=play
        runtime="$runtime/client"
        url=${1:-${AZOPTAOS_DIRECTORY_URL:-}}
        if [[ -z "$url" && -r "$bundle/directory.url" ]]; then
            IFS= read -r url < "$bundle/directory.url" || true
        fi
        if [[ -z "$proton" ]]; then
            for steam_root in "${XDG_DATA_HOME:-"$HOME/.local/share"}/Steam" "$HOME/.steam/steam" \
                "$HOME/.var/app/com.valvesoftware.Steam/data/Steam"; do
                candidate="$steam_root/steamapps/common/Proton - Experimental/files"
                if [[ -x "$candidate/bin/wine" ]]; then
                    proton="$candidate"
                    break
                fi
            done
        fi
        if [[ -z "$proton" || ! -x "$proton/bin/wine" ]]; then
            printf '%s\n' 'Install Proton Experimental through Steam or set AZOPTAOS_PROTON_DIR to its files folder.' >&2
            exit 1
        fi
        if [[ ! -f "$source/Azoptaos.exe" || ! -d "$source/media" ]]; then
            printf '%s\n' 'Import Azoptaos 1.6 with tools/import-game.py or set AZOPTAOS_GAME_DIR.' >&2
            exit 1
        fi
        if [[ ! -f "$bundle/support/browser-hook.bin" ]]; then
            printf '%s\n' 'Build the client patch with python3 tools/build.py client.' >&2
            exit 1
        fi
        arguments=("$source" "$proton" "$url")
        extra_binds=(--bind "$host_runtime" "$host_runtime")
        display=(--ro-bind /tmp/.X11-unix /tmp/.X11-unix --unsetenv WAYLAND_DISPLAY
                 --setenv XAUTHORITY "${XAUTHORITY:-$HOME/.Xauthority}") ;;
esac

for tool in bwrap flock python3; do
    if ! command -v "$tool" >/dev/null; then
        printf 'The launcher requires %s.\n' "$tool" >&2
        exit 1
    fi
done

umask 077
mkdir -p -- "$runtime" "$host_runtime"
exec 9>"$runtime/process.lock"
flock -n 9 || { printf '%s\n' 'This Azoptaos mode is already running.' >&2; exit 1; }
log="$runtime/$mode.log"
printf 'Azoptaos %s log: %s\n' "$mode" "$log"

launch=(bwrap --die-with-parent --ro-bind / / --dev-bind /dev /dev --tmpfs /tmp
    --bind "$runtime" "$runtime" "${extra_binds[@]}" "${display[@]}" --setenv PYTHONDONTWRITEBYTECODE 1 \
    -- python3 "$bundle/support/launch.py" "$mode" "$bundle" "$runtime" "${arguments[@]}")
if [[ "$mode" == host ]]; then
    "${launch[@]}" 2>&1 | tee "$log"
elif ! "${launch[@]}" >"$log" 2>&1; then
    tail -n 12 -- "$log" >&2
    exit 1
fi
