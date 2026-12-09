"""Install the native Server Browser in a verified Azoptaos 1.6 executable copy."""

import hashlib
from pathlib import Path
import struct


CLIENT_SHA256 = '416b462dda457e3379fb393a098121d7aff45f0f1c0f30ceb012a6a1eaa9cb16'
TEXT_RAW = 0x400
TEXT_ADDRESS = 0x401000
DATA_RVA = 0x14C000
PAGE_SIZE = 0x1000
CODE_RVA = DATA_RVA + PAGE_SIZE
HOOK_ADDRESS = 0x400000 + CODE_RVA
FILE_ALIGNMENT = 0x200
CODE_LIMIT = 2 * PAGE_SIZE

BRANCHES = (
    # Play opens the list. The legacy server panel is used for Direct Join.
    (0x4557D4, b'\xe8\xd7\x8d\x00\x00', b'\xe9'),
    (0x4564D6, b'\x0f\x84\xbf\x09\x00\x00', b'\x0f\x84'),
    (0x4564E2, b'\x0f\x84\xaf\x09\x00\x00', b'\x0f\x84'),
    # Back on sign-in returns to the browser after the original disconnect.
    (0x455A60, b'\xe8\x8b\x96\x00\x00', b'\xe9'),
    (0x47849B, b'\x68\x4a\x9c\x00\x00', b'\xe9'),
    (0x47804E, b'\x68\x40\x9c\x00\x00', b'\xe9'),
    (0x4BCDB0, b'\x6a\xff\x64\xa1\x00\x00\x00\x00', b'\xe9'),
    # Mouse release and the per-frame GUI hover update drive the new overlay.
    (0x4555E1, b'\x8b\x3d\x44\x8b\x50\x00', b'\xe9'),
    (0x46321C, b'\xe8\x9f\x41\x00\x00', b'\xe8'),
)


def file_offset(address):
    return address - TEXT_ADDRESS + TEXT_RAW


def append_browser_sections(binary, payload):
    pe, = struct.unpack_from('<I', binary, 0x3C)
    count, = struct.unpack_from('<H', binary, pe + 6)
    optional_size, = struct.unpack_from('<H', binary, pe + 20)
    optional = pe + 24
    section = optional + optional_size + count * 40
    image_size, = struct.unpack_from('<I', binary, optional + 56)
    if image_size != DATA_RVA or section + 80 > TEXT_RAW or any(binary[section:section + 80]):
        raise ValueError('The executable has no room for the browser sections.')
    if not payload or len(payload) > CODE_LIMIT or len(binary) % FILE_ALIGNMENT:
        raise ValueError('The browser code does not fit the executable layout.')
    code = len(binary)
    raw_size = (len(payload) + FILE_ALIGNMENT - 1) & -FILE_ALIGNMENT
    struct.pack_into('<8s6I2HI', binary, section, b'.azlist', PAGE_SIZE, DATA_RVA,
                     0, 0, 0, 0, 0, 0, 0xC0000080)
    struct.pack_into('<8s6I2HI', binary, section + 40, b'.azcode', len(payload), CODE_RVA,
                     raw_size, code, 0, 0, 0, 0, 0x60000020)
    struct.pack_into('<H', binary, pe + 6, count + 2)
    loaded_code = (len(payload) + PAGE_SIZE - 1) & -PAGE_SIZE
    struct.pack_into('<I', binary, optional + 56, CODE_RVA + loaded_code)
    code_size, = struct.unpack_from('<I', binary, optional + 4)
    struct.pack_into('<I', binary, optional + 4, code_size + raw_size)
    uninitialized, = struct.unpack_from('<I', binary, optional + 12)
    struct.pack_into('<I', binary, optional + 12, uninitialized + PAGE_SIZE)
    binary.extend(payload.ljust(raw_size, b'\0'))


def install(binary):
    if hashlib.sha256(binary).hexdigest() != CLIENT_SHA256:
        raise ValueError('This browser requires the original Azoptaos 1.6 executable.')

    payload = Path(__file__).with_name('browser-hook.bin').read_bytes()
    table = struct.Struct(f'<{len(BRANCHES)}I')
    targets = table.unpack_from(payload)
    if any(not HOOK_ADDRESS + table.size <= target < HOOK_ADDRESS + len(payload) for target in targets):
        raise ValueError('Invalid native browser entry points.')

    patched = bytearray(binary)
    append_browser_sections(patched, payload)
    for (address, original, opcode), target in zip(BRANCHES, targets):
        start = file_offset(address)
        stop = start + len(original)
        if binary[start:stop] != original:
            raise ValueError(f'The original instruction at {address:#x} did not match.')
        branch = opcode + struct.pack('<i', target - address - len(opcode) - 4)
        patched[start:stop] = branch.ljust(len(original), b'\x90')
    return patched
