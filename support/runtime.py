import os
import string
import subprocess
import time


def write_atomic(target, contents):
    temporary = target.with_suffix('.tmp')
    temporary.write_bytes(contents)
    for attempt in range(10):
        try:
            temporary.replace(target)
            return
        except PermissionError as error:
            # The Windows client briefly holds the snapshot open without delete sharing.
            if getattr(error, 'winerror', None) not in (5, 32, 33) or attempt == 9:
                raise
            time.sleep(0.02)


def wait_for(process, log, message, stop):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if message in log.read_text(errors='replace'):
            print(message, flush=True)
            return
        if process.poll() is not None:
            break
        if stop.wait(0.1):
            raise InterruptedError('Server startup was stopped.')
    raise SystemExit(f'Server did not become ready. See {log}')


def stop_server(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def start_server(stack, bundle, state, address, name, ready, advertisement='', publish_population=False, *, stop):
    data = state / 'server-data'
    for letter in '0' + string.ascii_uppercase:
        (data / 'Data' / letter).mkdir(parents=True, exist_ok=True)
    log = state / (name + '.log')
    output = stack.enter_context(log.open('w'))
    process = subprocess.Popen(['stdbuf', '-oL', str(bundle / 'server' / name)], cwd=data,
                               env={**os.environ, 'KITO_HOST_ADDRESS': address,
                                    'KITO_PUBLIC_LISTING': advertisement,
                                    'KITO_PUBLISH_POPULATION': '1' if publish_population else ''},
                               stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT)
    stack.callback(stop_server, process)
    wait_for(process, log, ready, stop)
    return process


def start_client(stack, proton, player):
    env = dict(os.environ)
    game = player / 'game'
    if proton is None:
        command = [str(game / 'Azoptaos.exe')]
    else:
        command = [str(proton / 'bin' / 'wine'), 'Azoptaos.exe']
        env.update(HOME=str(player / 'home'), WINEPREFIX=str(player / 'prefix'),
                   XDG_CACHE_HOME=str(player / 'cache'), XDG_CONFIG_HOME=str(player / 'config'),
                   XDG_DATA_HOME=str(player / 'data'), WINEDEBUG='-all',
                   WINEDLLPATH=f'{proton}/lib/vkd3d:{proton}/lib/wine')
    output = stack.enter_context((player / 'client.log').open('w'))
    process = subprocess.Popen(command, cwd=game, env=env, stdout=output, stderr=subprocess.STDOUT)
    stack.callback(stop_server, process)
    print(f'Client process {process.pid} started in {player}', flush=True)
    return process
