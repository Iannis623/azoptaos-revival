"""Pass commands and status between the native Play screen and its launcher."""

import os
import struct
import sys
from threading import Event, Lock, Thread

from runtime import write_atomic
from tunnel import PORTS


HOST_REQUEST = 'host.request'
HOST_STATUS = 'host.status'
REQUEST = struct.Struct('<BB30s16s16s')
STATUS = struct.Struct('<I16sHH12x80s80s')
IDLE, STARTING, RUNNING, STOPPING, ERROR = range(5)


class InGameHost:
    def __init__(self, bundle, runtime, game, run_host):
        self.bundle = bundle
        self.runtime = runtime
        self.run_host = run_host
        self.request = game / HOST_REQUEST
        self.status = game / HOST_STATUS
        self.exit = Event()
        self.stop = Event()
        self.status_lock = Lock()
        self.worker = None
        self.watcher = Thread(target=self.watch)

    def __enter__(self):
        self.request.unlink(missing_ok=True)
        if os.name == 'nt':
            self.report(ERROR, 'Hosting is available through the Linux launcher.')
        else:
            self.report(IDLE, 'Server is stopped')
        self.watcher.start()
        return self

    def __exit__(self, *_exception):
        self.exit.set()
        self.watcher.join()

    def report(self, state, message, bind='', advertised=None):
        share = ''
        if advertised:
            share = f'Share {advertised.address}  |  UDP {advertised.login} / {advertised.world}'
        def encode(text):
            return text.encode('ascii', 'replace')[:79]
        with self.status_lock:
            if state == STOPPING:
                self.stop.set()
            if self.stop.is_set() and state == RUNNING:
                return
            write_atomic(self.status, STATUS.pack(
                state, bind.encode('ascii'), PORTS['login'], PORTS['world'], encode(message), encode(share)))

    def watch(self):
        try:
            while not self.exit.wait(0.15):
                try:
                    data = self.request.read_bytes()
                except FileNotFoundError:
                    continue
                if len(data) < REQUEST.size:
                    continue
                if len(data) == REQUEST.size:
                    self.dispatch(*REQUEST.unpack(data))
                self.request.unlink(missing_ok=True)
        finally:
            self.stop.set()
            if self.worker:
                self.worker.join()

    def dispatch(self, command, publish, name, bind, public):
        running = self.worker is not None and self.worker.is_alive()
        if command == 2 and running:
            self.report(STOPPING, 'Stopping server...')
        if command == 1 and not running and os.name != 'nt':
            self.stop.clear()
            self.report(STARTING, 'Starting server...')
            self.worker = Thread(target=self.start, args=(publish, name, bind, public))
            self.worker.start()

    def start(self, publish, name, bind, public):
        import fcntl

        def decode(field):
            return field.split(b'\0', 1)[0].decode('ascii').strip()

        try:
            name, bind, public = map(decode, (name, bind, public))
            options = ['--advertise' if publish else '--no-advertise']
            listing = self.bundle / 'host-listing.json'
            relay = self.bundle / 'host-relay.json'
            listed = publish and listing.is_file()
            if listed:
                options += ['--listing', str(listing)]
                if relay.is_file():
                    options += ['--relay-access', str(relay)]
            else:
                bind = bind or public or '127.0.0.1'
                public = public or bind
                name = name or 'My World'
            for flag, value in (('--name', name), ('--bind', bind), ('--public-ip', public)):
                if value:
                    options.append(f'{flag}={value}')

            self.runtime.mkdir(parents=True, exist_ok=True)
            with (self.runtime / 'process.lock').open('a') as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as error:
                    raise ValueError('Another server is already open for this copy.') from error
                self.run_host(self.bundle, self.runtime, options, stop=self.stop,
                              on_ready=lambda *values: self.report(RUNNING, *values))
        except (OSError, KeyError, TypeError, ValueError, SystemExit) as error:
            if not self.stop.is_set():
                print(f'In-game host: {error}', file=sys.stderr, flush=True)
                message = str(error) if isinstance(error, ValueError) else 'Server failed to start. See the host logs.'
                self.report(ERROR, message)
                return
        self.report(IDLE, 'Server is stopped')
